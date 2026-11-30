# Dreame DD20 para Home Assistant

Supervisa y ajusta el deshumidificador Dreame DD20 desde Home Assistant a través de la nube de Dreamehome.

![Ilustración de un deshumidificador blanco sobre un fondo azul claro](assets/dd20-cover.jpg)

## Compatibilidad

| Requisito | Detalle |
| --- | --- |
| Deshumidificador | Dreame DD20, modelo `dreame.dehum.u2512` |
| Home Assistant | Core `2026.11.3` o posterior |
| Configuración | DD20 vinculado a una cuenta de Dreamehome |
| Conexión | Nube de Dreamehome mediante HTTPS, con sondeo cada 30 segundos por defecto |

La integración es comunitaria. Esta beta expone los controles directamente y conserva los 14 sensores anteriores. Los comandos están pendientes de validar en un DD20 físico. El acceso LAN y el estado del prefiltro están pendientes.

## Instalación desde Marketplace

1. En Home Assistant, abre **Ajustes → Marketplace** y selecciona **Añadir desde enlace**.
2. Introduce `https://github.com/Carbanog/dreame_dehum` y selecciona **Añadir**. Conecta tu cuenta de GitHub si Marketplace lo solicita.
3. Abre **Dreame Dehumidifier**, selecciona **Instalar** y revisa que el cuadro muestre la versión `v0.1.8` o una posterior. Reinicia Home Assistant si se indica.
4. Si no se abre la configuración al terminar, ve a **Ajustes → Dispositivos y servicios → Añadir integración** y elige **Dreame Dehumidifier**. Introduce las credenciales en Home Assistant, selecciona la región de tu cuenta de Dreamehome y elige el DD20.

Si ya tienes instalada la versión de laboratorio, busca la actualización en **Ajustes → Actualizaciones**. Conserva la entrada de integración para mantener las entidades existentes y reinicia después de actualizar. El proyecto original comparte el dominio `dreame_dehum`, así que usa una sola variante por instalación.

Consulta la [guía oficial de Marketplace](https://www.home-assistant.io/integrations/marketplace/#custom-repositories) para conectar GitHub o añadir repositorios personalizados.

## Entidades disponibles

| Grupo | Lecturas |
| --- | --- |
| Encendido | **Estado de encendido** (Apagado, Precalentando, Encendido) y sensor binario **Encendido** |
| Humedad | Humedad ambiente y consigna de humedad |
| Funcionamiento | Modo (Auto, Sueño, Secado de colada, Personalizado) y velocidad del ventilador |
| Opciones | Oscilación, plasma, bloqueo infantil y tono de tecla |
| Temporizador | Duración y estado activo |
| Secado | Secado de aire y ajuste de secado automático tras el apagado |

El sensor binario **Encendido** se activa desde el precalentamiento. Una transición corta puede ocurrir entre dos sondeos. La consigna se contrastó con Dreamehome en modo **Personalizado**.

## Controles

- Encendido y apagado, modo, oscilación, bloqueo infantil, tono de tecla y plasma.
- Consigna de **40 a 80 %** en pasos de **5 %** y velocidad del ventilador. Estos controles aparecen como no disponibles en otros modos. Selecciona **Personalizado** y espera a que se refleje el cambio.
- Temporizador de **1 a 12 horas**. Ajusta a **0** para cancelarlo.
- Secado de aire y secado automático tras el apagado. El secado manual puede iniciarse cuando el DD20 está encendido.

Al instalar la beta, los controles se muestran sin configuración adicional. Tras un comando, Home Assistant intenta leer el ajuste para confirmar el cambio. Si Dreamehome tarda en reflejarlo, el siguiente sondeo vuelve a comprobarlo. Las escrituras sucesivas al mismo DD20 se envían en orden, dejando al menos tres segundos entre el final de una y el inicio de la siguiente.

## Ayuda y privacidad

- **El dispositivo no aparece.** Comprueba que el DD20 esté vinculado a Dreamehome, que uses la región de esa cuenta y que el modelo coincida.
- **El equipo está apagado o sin conexión.** Las entidades pueden aparecer como no disponibles hasta que Dreamehome vuelva a responder.
- **Las lecturas tardan en actualizarse.** Espera al siguiente sondeo. El intervalo se puede ajustar en las opciones de la integración.
- **Home Assistant pide reautenticar.** Introduce de nuevo las credenciales desde el aviso de Home Assistant.

Home Assistant guarda las credenciales en la entrada de configuración. El diagnóstico de la integración solo incluye el modelo conocido y el estado del perfil. Para [informar de un problema](https://github.com/Carbanog/dreame_dehum/issues), indica la versión de Home Assistant, la versión de la integración y el comportamiento observado. Omite credenciales, capturas de cuenta e identificadores del dispositivo.

## Licencia y agradecimientos

Publicado bajo [licencia MIT](LICENSE). Deriva de [ha-dreame-dehum v0.1.7](https://github.com/vittorioallegra/ha-dreame-dehum/releases/tag/v0.1.7). Consulta [NOTICE](NOTICE) para ver las atribuciones.

Si el proyecto te resulta útil, puedes [apoyar su mantenimiento](https://buymeacoffee.com/Carbanog).
