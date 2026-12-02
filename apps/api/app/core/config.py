from decimal import Decimal
from pathlib import Path

from pydantic import EmailStr, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


API_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = API_ROOT / ".env"


class Settings(BaseSettings):
    """Configuración de la aplicación mediante variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Transporte Interprovincial API"

    database_url: str = "sqlite:///./transporte.db"
    database_echo: bool = False
    advertising_daily_rate: Decimal = Field(
        default=Decimal("2.00"),
        gt=0,
        max_digits=10,
        decimal_places=2,
    )
    advertising_max_slots_per_cooperative: int = Field(default=5, gt=0)
    admin_email: EmailStr | None = None
    admin_password: SecretStr | None = None

    # Autenticación JWT
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = Field(
        default=15,
        gt=0,
    )
    # Configuración de la cookie de autenticación
    auth_cookie_name: str = "access_token"
    auth_cookie_path: str = "/api/v1"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: str = "lax"

    # Origen permitido para solicitudes autenticadas en desarrollo
    frontend_origin: str = "http://localhost:5173"
    # Dirección pública del sistema para los enlaces que van en los correos.
    # Si no se configura se usa frontend_origin.
    public_app_url: str | None = None

    # Servicio de rutas (formato OSRM) para trazar el recorrido de un viaje por carretera.
    # Déjalo vacío para desactivarlo: el mapa usará líneas rectas entre las paradas.
    road_routing_url: str | None = "https://router.project-osrm.org"
    road_routing_timeout_seconds: float = Field(default=5, gt=0)

    # Archivos subidos (comprobantes y documentos). La carpeta es relativa a apps/api.
    uploads_dir: str = "uploads"
    max_upload_size_mb: int = Field(default=5, gt=0)

    # Datos de pago de demostración que se muestran al comprar.
    # Son ficticios: no corresponden a una cuenta real.
    payment_bank_name: str = "Banco Pichincha"
    payment_account_type: str = "Ahorros"
    payment_account_number: str = "2200000000"
    payment_account_holder: str = "Transporte Interprovincial (demostración)"
    payment_account_email: str = "pagos@transporte-demo.ec"
    payment_account_id_number: str = "0000000000"
    payment_deuna_qr: str = "DEMO-DEUNA-TRANSPORTE-INTERPROVINCIAL"

    # Envío de correos. Con email_enabled en False no se envía nada: el
    # contenido del correo se escribe en la consola del backend.
    email_enabled: bool = False
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, gt=0)
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from: str | None = None
    smtp_use_tls: bool = True
    verification_code_expire_minutes: int = Field(default=15, gt=0)
    # Google Wallet
    google_wallet_issuer_id: str | None = None
    google_wallet_service_account_email: str | None = None
    google_wallet_private_key_path: str | None = None
    google_wallet_class_suffix: str = "interprovincial_ticket"

    # Apple Wallet
    apple_wallet_pass_type_identifier: str | None = None
    apple_wallet_team_identifier: str | None = None
    apple_wallet_organization_name: str = "Transporte Interprovincial"
    apple_wallet_signing_certificate_path: str | None = None
    apple_wallet_private_key_path: str | None = None
    apple_wallet_wwdr_certificate_path: str | None = None
    apple_wallet_icon_path: str | None = None
    apple_wallet_icon_2x_path: str | None = None
    apple_wallet_private_key_password: SecretStr | None = None

settings = Settings()