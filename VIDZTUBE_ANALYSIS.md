# VIDZTUBE - Análisis y Especificaciones del Proyecto

## Descripción General
VIDZTUBE es una plataforma de streaming de videos estilo YouTube con sistema de membresía premium y pagos en Monero.

## Características Principales

### 1. Estructura de Videos
- **Videos Destacados**: Panel principal mostrando contenido popular (requiere premium)
- **Videos Gratuitos**: Sección separada accesible sin suscripción
- **Sistema Premium**: Contenido exclusivo para usuarios con suscripción activa

### 2. Sistema de Usuarios
- **Registro sin Email**: Solo nombre de usuario y contraseña
- **Captcha Anti-Spam**: Protección contra multicuentas y bots
- **Base de Datos SQLite**: Almacenamiento local de usuarios
- **Sin Cookies**: Cumplimiento estricto de sin rastreo

### 3. Sistema de Pagos
- **Monero (XMR)**: Única criptomoneda aceptada
- **Suscripción Premium**: Pago automático para activar cuenta premium
- **Sistema de Tokens**: 1 USD en XMR = 100 tokens
- **Descarga Premium**: 100 tokens por descarga de video premium

### 4. Características de Usuario
- **Favoritos**: Guardar videos preferidos
- **Historial**: Registro de videos vistos
- **Calificación**: Sistema de 5 estrellas para videos premium
- **Búsqueda Avanzada**: Por tags, duración, calificación, fecha

### 5. Requisitos Técnicos
- **Sin JavaScript**: Frontend 100% HTML/CSS
- **Python Backend**: Flask como framework web
- **SQLite**: Base de datos local
- **Kali Linux**: Sistema operativo objetivo
- **Sin Cookies**: Cumplimiento estricto

### 6. Seguridad
- **Cifrado de Videos**: Protección con pgKey
- **Protección de Descargas**: Solo mediante tokens
- **Transacciones Seguras**: Información de pagos sin comprometer seguridad

### 7. Internacionalización
- **Idiomas**: Inglés (predeterminado), Español, Ruso, Francés, Portugués, Mandarín, Japonés
- **Selector de Bandera**: Cambio dinámico de idioma

### 8. Características Adicionales
- **Sistema de Comentarios**: Para videos premium
- **Categorías de Videos**: Organización por géneros
- **API REST**: Para futura app móvil
- **Estadísticas**: Métricas de usuario
- **Modo Oscuro/Claro**: Tema personalizable
- **Diseño Responsivo**: Optimizado para móviles

## Arquitectura del Sistema

### Backend (Python/Flask)
- Autenticación de usuarios
- Gestión de pagos Monero
- Control de acceso a contenido
- API para frontend

### Frontend (HTML/CSS)
- Interfaz estilo YouTube
- Sin JavaScript
- Diseño responsivo
- Internacionalización

### Base de Datos
- Usuarios y credenciales
- Videos y metadatos
- Transacciones y tokens
- Favoritos e historial

## Instalación en Kali Linux
- Scripts de instalación automática
- Dependencias Python
- Configuración de servidor
- Guía de despliegue

## Seguridad Implementada
- Sin cookies de rastreo
- Validación de entrada
- Cifrado de archivos sensibles
- Logs de auditoría
- Protección contra ataques comunes

## Futuras Mejoras
- App móvil nativa
- Sistema de notificaciones
- Integración con más criptomonedas
- Análisis avanzado de usuarios
- Sistema de recomendaciones