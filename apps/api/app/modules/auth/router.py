
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.csrf import validate_request_origin
from app.core.database import get_db
from app.core.dependencies import get_current_account
from app.modules.accounts.models import Account, AccountType
from app.modules.auth.schemas import (
    EmailRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    ResetPasswordRequest,
    SignupRequest,
    SignupResponse,
    VerifyEmailRequest,
)
from app.modules.auth.service import (
    EmailNotVerifiedError,
    InvalidCredentialsError,
    SignupConflictError,
    authenticate_account,
    register_passenger,
    request_password_reset,
    resend_verification_code,
    reset_password,
    verify_email,
)
from app.modules.auth.tokens import create_access_token
from app.modules.auth.verification import InvalidVerificationCodeError
from app.modules.passengers.linking import PassengerLinkError
from app.modules.roles_permissions.seed import (
    COOPERATIVE_BUS_STAFF_ROLE,
    COOPERATIVE_CLERK_ROLE,
)

from app.modules.login_attempts.service import (
    is_login_blocked,
    register_failed_login,
)



router = APIRouter(
    prefix="/auth",
    tags=["Autenticación"],
)


def _account_type_for_response(account: Account) -> str:
    if (
        account.account_type == AccountType.COOPERATIVE
        and account.role is not None
        and account.role.code == COOPERATIVE_CLERK_ROLE
    ):
        return "oficinista"
    if (
        account.account_type == AccountType.COOPERATIVE
        and account.role is not None
        and account.role.code == COOPERATIVE_BUS_STAFF_ROLE
    ):
        return "personal_bus"
    return account.account_type.value


def get_client_ip(request: Request) -> str:
    """
    IP de la conexión para el control de intentos.

    No confiamos en X-Forwarded-For enviado por el cliente.
    """
    return request.client.host if request.client is not None else "unknown"


@router.post(
    "/signup",
    response_model=SignupResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(
    data: SignupRequest,
    db: Annotated[Session, Depends(get_db)],
) -> SignupResponse:
    """Registra una cuenta pública de pasajero."""

    try:
        return register_passenger(db, data)

    except SignupConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error



@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> LoginResponse:
    """Autentica una cuenta activa y controla los intentos fallidos."""

    ip_address = get_client_ip(request)

    # 1. Comprobar si alcanzó el límite de intentos.
    if is_login_blocked(db, str(data.email), ip_address):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos. Inténtalo más tarde.",
        )

    # 2. Verificar las credenciales.
    try:
        account, access_token = authenticate_account(
            db,
            str(data.email),
            data.password,
        )

    except InvalidCredentialsError as error:
        # 3. Registrar el fallo de forma persistente.
        register_failed_login(
            db,
            str(data.email),
            ip_address,
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos.",
        ) from error

    except EmailNotVerifiedError as error:
        # No cuenta como intento fallido: la contraseña era correcta.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "email_not_verified",
                "message": str(error),
            },
        ) from error

    # 4. Establecer la cookie tras autenticar correctamente.
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path=settings.auth_cookie_path,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )

    response.headers["Cache-Control"] = "no-store"

    return LoginResponse(
        accountId=account.id,
        email=account.email,
        accountType=_account_type_for_response(account),
    )



RESEND_VERIFICATION_MESSAGE = (
    "Si la cuenta existe y está pendiente de verificación, enviamos un nuevo "
    "código a tu correo. Revisa también la carpeta de spam."
)


@router.post(
    "/verify-email",
    response_model=MessageResponse,
)
def verify_email_endpoint(
    data: VerifyEmailRequest,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> MessageResponse:
    """Verifica el correo de un pasajero con el código de 6 dígitos."""

    try:
        verify_email(db, str(data.email), data.code)
    except InvalidVerificationCodeError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except PassengerLinkError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return MessageResponse(
        message="Tu correo fue verificado. Ya puedes iniciar sesión."
    )


@router.post(
    "/verify-email/resend",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def resend_verification_code_endpoint(
    data: EmailRequest,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> MessageResponse:
    """
    Reenvía el código de verificación.

    Responde siempre lo mismo, exista o no la cuenta y aunque no haya pasado
    la espera mínima, para no revelar qué correos están registrados.
    """

    resend_verification_code(db, str(data.email))
    return MessageResponse(message=RESEND_VERIFICATION_MESSAGE)


FORGOT_PASSWORD_MESSAGE = (
    "Si el correo está registrado, enviamos un código para restablecer tu "
    "contraseña. Revisa también la carpeta de spam."
)


@router.post(
    "/password/forgot",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def forgot_password(
    data: EmailRequest,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> MessageResponse:
    """
    Solicita un código para restablecer la contraseña.

    Responde siempre el mismo mensaje para no revelar qué correos están
    registrados.
    """

    request_password_reset(db, str(data.email))
    return MessageResponse(message=FORGOT_PASSWORD_MESSAGE)


@router.post(
    "/password/reset",
    response_model=MessageResponse,
)
def reset_password_endpoint(
    data: ResetPasswordRequest,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> MessageResponse:
    """
    Establece una nueva contraseña con el código recibido por correo.

    Respeta el bloqueo por intentos fallidos del inicio de sesión y cada
    código incorrecto cuenta como un intento fallido.
    """

    email = str(data.email)
    ip_address = get_client_ip(request)

    if is_login_blocked(db, email, ip_address):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos. Inténtalo más tarde.",
        )

    try:
        reset_password(db, email, data.code, data.password)
    except InvalidVerificationCodeError as error:
        register_failed_login(db, email, ip_address)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error
    except PassengerLinkError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error

    return MessageResponse(
        message="Tu contraseña fue actualizada. Ya puedes iniciar sesión."
    )


@router.get(
    "/me",
    response_model=LoginResponse,
)
def get_me(
    response: Response,
    account: Annotated[Account, Depends(get_current_account)],
) -> LoginResponse:
    """Devuelve información pública de la cuenta autenticada."""

    response.headers["Cache-Control"] = "no-store"

    return LoginResponse(
        accountId=account.id,
        email=account.email,
        accountType=_account_type_for_response(account),
    )


@router.post(
    "/refresh",
    response_model=LoginResponse,
)
def refresh_session(
    response: Response,
    account: Annotated[Account, Depends(get_current_account)],
    _: Annotated[None, Depends(validate_request_origin)],
) -> LoginResponse:
    """Renueva la cookie JWT sin cambiar la cuenta autenticada."""
    access_token = create_access_token(
        account_id=account.id,
        account_type=account.account_type.value,
    )
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=access_token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path=settings.auth_cookie_path,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        accountId=account.id,
        email=account.email,
        accountType=_account_type_for_response(account),
    )


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout(
    response: Response,
    _: Annotated[None, Depends(validate_request_origin)],
) -> None:
    """Elimina la cookie de autenticación del navegador."""

    response.delete_cookie(
        key=settings.auth_cookie_name,
        path=settings.auth_cookie_path,
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )

    response.headers["Cache-Control"] = "no-store"
