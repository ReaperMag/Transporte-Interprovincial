<a id="readme-top"></a>

<div align="center">

  <img src="logo.jpg" alt="Logo de Transporte Interprovincial" width="160">

  # 🚌 Transporte Interprovincial 🇪🇨

  ### 🎫 Aplicación web para la gestión y venta de pasajes interprovinciales

  **Conectando destinos, facilitando viajes y mejorando la experiencia de los pasajeros.**

  [![GitHub contributors](https://img.shields.io/github/contributors/ReaperMag/Transporte-Interprovincial?style=for-the-badge)](https://github.com/ReaperMag/Transporte-Interprovincial/graphs/contributors)
  [![GitHub issues](https://img.shields.io/github/issues/ReaperMag/Transporte-Interprovincial?style=for-the-badge)](https://github.com/ReaperMag/Transporte-Interprovincial/issues)
  [![GitHub stars](https://img.shields.io/github/stars/ReaperMag/Transporte-Interprovincial?style=for-the-badge)](https://github.com/ReaperMag/Transporte-Interprovincial/stargazers)
  ![Estado del proyecto](https://img.shields.io/badge/Estado-En%20desarrollo-orange?style=for-the-badge)
  [![Versión](https://img.shields.io/badge/Versi%C3%B3n-1.1.0-beta.1-purple?style=for-the-badge)](CHANGELOG.md)
  ![Plataforma](https://img.shields.io/badge/Plataforma-Web-blue?style=for-the-badge)
  ![País](https://img.shields.io/badge/Pa%C3%ADs-Ecuador-yellow?style=for-the-badge)
  ![Licencia: GPL-3.0](https://img.shields.io/badge/Licencia-GPL--3.0-blue?style=for-the-badge)

  **🗺️ Planifica rutas · 💺 Elige tu asiento · 💳 Gestiona pagos · 🎟️ Valida boletos**

  [📌 Acerca del proyecto](#-acerca-del-proyecto) ·
  [✨ Funcionalidades](#-funcionalidades-principales) ·
  [🚀 Instalación](#-instalación-y-ejecución) ·
  [🤝 Contribuciones](#-contribuciones)
  [🐛 Reportar un error](https://github.com/ReaperMag/Transporte-Interprovincial/issues) ·
  [💡 Solicitar una mejora](https://github.com/ReaperMag/Transporte-Interprovincial/issues)

</div>

---

## 📚 Tabla de contenidos

- [🚌 Acerca del proyecto](#-acerca-del-proyecto)
- [🎯 Objetivos](#-objetivos)
- [👥 Módulos y roles del sistema](#-módulos-y-roles-del-sistema)
- [✨ Funcionalidades principales](#-funcionalidades-principales)
- [🧰 Tecnologías y herramientas](#-tecnologías-y-herramientas)
- [🚀 Instalación y ejecución](#-instalación-y-ejecución)
- [📍 Estado del proyecto](#-estado-del-proyecto)
- [🤝 Contribuciones](#-contribuciones)
- [📄 Licencia](#-licencia)
- [📬 Contacto](#-contacto)
- [📖 Guía de contribución](#-contribuciones)

---

## 🚌 Acerca del proyecto

**Transporte Interprovincial** es una aplicación web académica orientada a facilitar la búsqueda, administración y venta de pasajes de transporte interprovincial en Ecuador. La plataforma busca reunir en un mismo sistema a las cooperativas de transporte, el personal de oficina, el personal de los buses y los pasajeros.

El sistema contempla la administración de cooperativas, buses, rutas, frecuencias, hojas de ruta, asientos, reservas, pagos y boletos. También considera la validación de boletos durante el viaje y el envío de notificaciones sobre los cambios importantes en las compras.

Este proyecto se desarrolla como parte del proyecto del segundo parcial de la asignatura **Manejo y Configuración de Software**, de la Carrera de Software de la **Universidad Técnica de Ambato**.

### 🌟 ¿Qué busca mejorar?

- 🏢 Organizar la información de las cooperativas y sus unidades.
- 🗺️ Facilitar la consulta de rutas, frecuencias y destinos.
- 💺 Ayudar a los pasajeros a seleccionar asientos disponibles.
- 🎟️ Centralizar los procesos de reserva, compra y validación de boletos.
- 💳 Llevar un control de los pagos y sus comprobantes.
- 🔄 Favorecer el trabajo colaborativo mediante Git, GitHub y una herramienta de seguimiento de cambios.

## 🎯 Objetivos

- 📂 Centralizar la información de cooperativas, buses, rutas y frecuencias.
- 🔎 Facilitar la búsqueda de viajes y la selección de asientos disponibles.
- 🧾 Gestionar la compra, reserva, revisión de comprobantes y emisión de boletos.
- 🚌 Apoyar la planificación diaria de los buses mediante hojas de ruta.
- 📱 Validar los boletos y registrar el acceso de los pasajeros al bus.
- 🔔 Considerar notificaciones relacionadas con reservas, pagos y compras.
- 🧑‍💻 Aplicar buenas prácticas de control de versiones y gestión de cambios durante el desarrollo colaborativo.

## 👥 Módulos y roles del sistema

El sistema contempla diferentes roles. Cada uno tendrá acceso a las funciones relacionadas con sus responsabilidades.

### 🔑 1. Administrador

El administrador se encarga de la gestión general de las cooperativas registradas en la plataforma.

- ➕ Crear cooperativas.
- 🔎 Consultar la información de las cooperativas.
- ✏️ Actualizar sus datos.
- 🗑️ Eliminar registros cuando corresponda.

### 🏢 2. Cooperativa

Cada cooperativa podrá gestionar la información operativa relacionada con sus buses, rutas y frecuencias.

- 🎨 Configurar elementos visuales de la cooperativa, como el logotipo y los colores.
- 🚌 Registrar y administrar sus buses y sus características.
- 🧩 Crear grupos de buses y asignar vehículos a cada grupo.
- 🕒 Registrar frecuencias con origen, destino, hora y número de resolución de referencia.
- 🗺️ Definir rutas directas y rutas con paradas intermedias.
- 📋 Elaborar hojas de ruta diarias a partir de las frecuencias activas y los buses disponibles.
- 🛠️ Organizar los días de parada de los vehículos.
- 🚍 Mantener buses de reserva para atender contingencias.

### 🧾 3. Oficinista

El oficinista se encarga de la venta presencial y de revisar los comprobantes de pago enviados por los pasajeros.

- 🎟️ Gestionar la venta de boletos en oficina.
- 💵 Registrar pagos en efectivo realizados en la oficina.
- 🏦 Revisar comprobantes de depósitos y transferencias.
- ✅ Aprobar comprobantes válidos.
- ❌ Rechazar comprobantes que no cumplan los requisitos.
- 🧾 Participar en el proceso de emisión del boleto una vez validado el pago.

### 🧑‍✈️ 4. Personal del bus

Este rol comprende al personal asignado al bus, como el conductor o controlador, según la organización del servicio.

- 🚌 Acceder a los viajes y buses que tenga asignados.
- ▶️ Iniciar y finalizar viajes.
- 📷 Validar boletos mediante la lectura de su código QR.
- 💺 Registrar la ocupación de los asientos.
- 📚 Consultar el historial y los reportes de viajes anteriores.
- 🎫 Registrar ventas de boletos durante el trayecto cuando existan asientos disponibles.
- 🧍 Ingresar los datos requeridos del pasajero, el precio y el destino correspondiente para las ventas durante el recorrido.

### 🧳 5. Usuario final o pasajero

El pasajero podrá consultar las opciones de viaje y gestionar sus compras desde la aplicación.

- 🔎 Buscar viajes por ciudad de origen, destino y fecha, incluso sin cuenta, desde la página principal.
- 🏢 Consultar y filtrar opciones por cooperativa.
- 💺 Filtrar por tipo de asiento, como normal o VIP, y por modalidad de recorrido.
- 🚌 Revisar la información disponible del bus y del recorrido.
- 🪑 Seleccionar asientos y registrar los datos de los pasajeros.
- 🧑‍🦽 Aplicar las categorías de descuento contempladas por el sistema, como menor de edad, tercera edad y discapacidad, sujetas a validación.
- ⏳ Reservar asientos durante un tiempo limitado.
- 💳 Seleccionar el método de pago y enviar el comprobante cuando corresponda.
- 🧾 Consultar el historial de compras y volver a visualizar sus boletos.
- 🔔 Recibir notificaciones sobre el estado de sus reservas, pagos y compras.

#### ✅ Estado actual de implementación del módulo del pasajero

El frontend del pasajero incorpora las siguientes funcionalidades:

- **Búsqueda de viajes:** consulta de ciudades, selección de origen, destino y fecha, y visualización de resultados disponibles.
- **Selección de asientos:** consulta de disponibilidad por viaje, selección de asientos y registro de los datos de los pasajeros.
- **Reservas:** creación, consulta del historial y cancelación según el estado de la reserva.
- **Desglose del precio:** en la confirmación de la reserva, en «Mis reservas» y en la página de pago, cada asiento muestra la tarifa base, el descuento con la categoría del pasajero y su porcentaje, y el precio final; los asientos sin descuento muestran solo su precio. Al final se muestran el subtotal, el ahorro por descuentos y el total. Todos los valores vienen de la API, que es la que calcula los descuentos.
- **Pagos:** consulta de información bancaria, registro de comprobantes de depósito o transferencia y carga de documentos para categorías con descuento.
- **Seguimiento de pagos:** consulta de estados, historial y motivos de rechazo cuando corresponda.
- **Boletos:** consulta de boletos emitidos, información del viaje, estado de vigencia y visualización del código QR.
- **Navegación:** integración de las funcionalidades en el panel y menú del pasajero.

**Flujo de compra:**

Buscar viaje → Seleccionar asientos → Crear reserva → Registrar comprobante → Revisión del oficinista → Emisión de boletos.

**Rutas principales:**

| Ruta | Funcionalidad |
|---|---|
| `/pasajero` | Panel principal |
| `/pasajero/perfil` | Perfil del pasajero |
| `/pasajero/viajes` | Búsqueda de viajes |
| `/pasajero/viajes/:tripId/asientos` | Selección de asientos y reserva |
| `/pasajero/reservas` | Historial y gestión de reservas |
| `/pasajero/reservas/:reservationId/pago` | Registro y consulta de pagos |
| `/pasajero/boletos` | Consulta de boletos y códigos QR |

**Búsqueda sin cuenta desde la página principal:**

Un visitante no registrado puede buscar viajes directamente en la página principal (`/`), debajo de la presentación del sistema, sin abrir otra pestaña ni iniciar sesión:

1. Elige el origen y el destino (provincia, cantón y localidad) y la fecha del viaje en el calendario. Se puede elegir cualquier día entre hoy y los próximos 90 días; los botones ‹ › avanzan de un día en un día.
2. Los resultados de esa fecha aparecen en la misma página. Cada viaje es una fila horizontal de ancho completo con, de izquierda a derecha: la hora de salida y la llegada aproximada (≈, calculada con la duración de la ruta), la ruta y su estado, la cooperativa y el bus, los asientos libres, el precio «Desde» con las tarifas por tipo de asiento y los botones. En tablet y celular la fila se reorganiza sin desplazamiento horizontal. Si ese día no hay viajes publicados, se muestra un aviso para probar otra fecha.
3. Al elegir un viaje («Elegir este viaje» o un clic en la fila), la fila se resalta y a la derecha aparece el **resumen**: detalles del viaje, el tipo de asiento con su precio, la cantidad de boletos (hasta los asientos libres, con un máximo de 10) y el **total estimado** para pasajeros regulares. Los descuentos de ley se aplican al registrar a los pasajeros, y el total final se confirma al crear la reserva. «Continuar con la reserva» sigue las mismas reglas que «Reservar». En tablet y celular, el resumen va debajo de la lista y una barra inferior muestra el total con el botón «Ver resumen».
4. «Ver asientos y tarifas» muestra la distribución del bus sin iniciar sesión.
5. «Reservar» pide iniciar sesión. Al ingresar, el pasajero vuelve a la selección de asientos de ese viaje. Si ya tiene sesión, entra directo. Quien no tiene cuenta puede crearla desde la vista de asientos o desde el menú.

| Ruta pública | Funcionalidad |
|---|---|
| `/` | Presentación y buscador de viajes (sección `#buscar`) |
| `/viajes` | Ruta anterior de búsqueda; redirige a `/#buscar` |
| `/viajes/:tripId/asientos` | Vista previa de asientos y tarifas sin iniciar sesión |

La búsqueda pública usa `GET /api/v1/trips/public/cities` y `GET /api/v1/trips/public/search?travel_date=AAAA-MM-DD`, que no requieren autenticación. El pasajero registrado usa el mismo calendario en su panel (`/pasajero`). Los detalles del parámetro de fecha están en la sección «Búsqueda de viajes» de `apps/api/README.md`.

**Verificaciones realizadas:** TypeScript, ESLint, compilación de producción y pruebas manuales de navegación en Inicio, Buscar viajes, Mis reservas, Mis boletos y Mi perfil.

**Pruebas pendientes:** validar el flujo completo de compra con viajes reales, aprobación de comprobantes y emisión de boletos.

**Google Wallet y Apple Wallet:** el pasajero puede agregar sus boletos a Google Wallet o Apple Wallet desde «Mis boletos», y a Google Wallet también desde el botón del correo de la compra. La integración es opcional y requiere configurar las credenciales indicadas en `apps/api/.env.example`; la guía de Google Wallet está en la sección Boletos de `apps/api/README.md`. Apple Wallet requiere una membresía pagada de Apple Developer.

## ✨ Funcionalidades principales

### 🔎 Búsqueda y selección de viajes

La aplicación permitirá consultar las frecuencias disponibles según el origen, destino y fecha del viaje. Los resultados podrán filtrarse por cooperativa, tipo de asiento y modalidad de recorrido.

Cuando la información esté disponible, se contempla mostrar datos del bus como número, placa, chasis, carrocería y fotografía.

### 🚌 Administración de buses y asientos

Cada cooperativa podrá registrar las características de sus buses y definir su distribución de asientos. Se consideran diferentes tipos de asiento, como normal y VIP, así como plantillas de distribución que contemplen los pisos y las características de cada vehículo.

### 🗺️ Rutas, frecuencias y hojas de ruta

Las frecuencias incluirán origen, destino, hora y un número de resolución ingresado como referencia. La cooperativa podrá seleccionar las frecuencias activas para organizar sus hojas de ruta diarias y asignar los buses correspondientes.

La planificación también contempla los días de parada de los vehículos y la disponibilidad de unidades de reserva para atender posibles contingencias.

### 🎟️ Reservas, pagos y boletos

El proceso de compra contempla los siguientes pasos:

1. 🔎 Buscar un viaje disponible.
2. 💺 Seleccionar los asientos.
3. 🧍 Ingresar los datos de los pasajeros.
4. 🧾 Revisar el resumen de la compra y los descuentos aplicables.
5. 💳 Elegir el método de pago.
6. 📤 Enviar el comprobante cuando se realice un depósito o transferencia.
7. 🕵️ Esperar la revisión del personal autorizado cuando corresponda.
8. 🎫 Obtener el boleto una vez cumplidas las condiciones requeridas.

Se consideran pagos en efectivo en oficina, depósitos y transferencias bancarias. Los comprobantes deberán ser revisados por el personal autorizado antes de confirmar el pago y emitir el boleto.

⏳ **Tiempo de reserva:** los asientos reservados tendrán un límite de tiempo para completar el proceso de pago. Si el tiempo vence sin que se cumplan las condiciones requeridas, los asientos podrán liberarse nuevamente.

### 📷 Validación de boletos mediante QR

El personal del bus podrá validar los boletos mediante el código QR asociado a cada compra. Una vez registrado el acceso, el boleto deberá quedar invalidado para evitar que se utilice nuevamente.

### 🧾 Venta de boletos durante el trayecto

Se contempla que el personal autorizado registre ventas durante el recorrido cuando existan asientos disponibles. En el registro se deberán considerar los datos del pasajero, el precio y el destino correspondiente.

### 🔔 Notificaciones e historial

Se contempla enviar notificaciones por correo electrónico sobre cambios relevantes del proceso de compra, como reservas, comprobantes, aprobaciones y emisión de boletos. Los usuarios podrán consultar su historial de compras y sus boletos.


## 🧰 Tecnologías y herramientas

| 🧩 Componente | 🛠️ Tecnología | 📂 Ubicación |
|---|---|---|
| 🖥️ Frontend | React, Vite y TypeScript | `apps/web` |
| ⚙️ Backend | FastAPI y SQLAlchemy (Python) | `apps/api` |
| 🔗 Tipos compartidos | Paquete de tipos compartidos | `packages/shared-types` |
| 🌿 Control de versiones | Git y Git Flow | GitHub |


## 🚀 Instalación y ejecución

### Requisitos

- Node.js y pnpm.
- Python y las dependencias del backend.
- Entorno virtual de Python configurado.
- Base de datos de desarrollo configurada.

### Iniciar el frontend

Desde la raíz del repositorio:

```bash
pnpm dev:web
```

El frontend estará disponible en:

`http://localhost:5173`

### Iniciar el backend

En otra terminal, desde la raíz del repositorio:

```bash
cd apps/api
```

Activar el entorno virtual existente, según su ubicación, y ejecutar:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

La documentación de la API estará disponible en:

`http://127.0.0.1:8000/docs`

**Nota:** el frontend utiliza el proxy de Vite para enviar las solicitudes `/api` al backend en el puerto `8000`. Ambos servidores deben estar funcionando.

Para probar el flujo completo del pasajero se requieren cooperativas, buses, rutas, frecuencias y viajes disponibles en la base de datos.


## 📍 Estado del proyecto

🚧 **En desarrollo académico.**

🏷️ **Versión actual:** `1.1.0-beta.1`. Algunas funcionalidades aún no están implementadas o usan datos de demostración.

📝 Consulta el [registro de cambios (CHANGELOG)](CHANGELOG.md) para ver las novedades de cada versión, los problemas conocidos y las notas para el equipo.

Las funcionalidades descritas representan el alcance previsto y deberán actualizarse conforme se implementen, prueben y validen los módulos.

🔎 Consulta las [issues abiertas](https://github.com/ReaperMag/Transporte-Interprovincial/issues) para revisar tareas, errores reportados y mejoras propuestas.

## 🤝 Contribuciones

¡La colaboración del equipo es fundamental! 💙 Antes de contribuir, revisa las reglas de ramas, commits y Pull Requests descritas en [Flujo de trabajo y control de cambios](#-contribuciones).

### 💡 ¿Cómo proponer un cambio?

1. 🔍 Crea o revisa una issue relacionada con la tarea.
2. 🌱 Crea la rama correspondiente siguiendo Git Flow.
3. 💻 Implementa los cambios y utiliza Conventional Commits.
4. 🧪 Ejecuta las verificaciones locales del área modificada.
5. 📤 Publica la rama y abre un Pull Request hacia la rama base correcta.
6. 👀 Espera las aprobaciones y la revisión funcional.
7. ✅ Integra los cambios mediante *merge commit* una vez aprobados.

- 🐛 [Reportar un error o proponer una mejora](https://github.com/ReaperMag/Transporte-Interprovincial/issues).

## 📄 Licencia

Este proyecto se distribuye bajo los términos de la **GNU General Public License v3.0 (GPL-3.0)**.

La licencia permite usar, estudiar, compartir y modificar el software conforme a sus condiciones. Cuando se redistribuye el programa o una versión modificada, deben respetarse los requisitos de la GPL, incluidos los avisos de licencia y las obligaciones aplicables sobre la disponibilidad del código fuente.

📜 Consulta el archivo [`LICENSE`](LICENSE) incluido en el repositorio para leer el texto completo de la licencia.

## 📬 Contacto

- 🐙 **Repositorio:** [ReaperMag/Transporte-Interprovincial](https://github.com/ReaperMag/Transporte-Interprovincial)
- 🐛 **Errores, preguntas y sugerencias:** [GitHub Issues](https://github.com/ReaperMag/Transporte-Interprovincial/issues)

---

<div align="center">

  ### 🚌 ¡Conectando destinos, facilitando viajes! 🇪🇨

  Desarrollado con 💙 como proyecto académico de la Carrera de Software de la Universidad Técnica de Ambato.

  ⭐ **Si te interesa el proyecto, puedes visitarlo y seguir su avance en GitHub.**

</div>

<p align="right"><a href="#readme-top">⬆️ Volver al inicio</a></p>
