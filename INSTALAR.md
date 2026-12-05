# Instalación paso a paso (Windows)

Está pensada para alguien que usa el computador de forma normal. Tarda unos 15 minutos la primera vez.

## Lo que necesitas antes
1. **Tu hoja de vida en PDF.**
2. **Una clave de API de Claude** (la «llave» para que el agente use a Claude). Se crea en la consola de desarrolladores de Anthropic: [instrucciones oficiales](https://platform.claude.com/docs/en/get-api-key). Ojo: la API se paga aparte de la suscripción de Claude.ai (según la documentación de Anthropic, tiene su propia facturación). Pon un límite de gasto bajo al crearla.
3. **(Recomendado) Una clave de JSearch**, que es la que trae ofertas reales de petróleo y energía. Es de OpenWeb Ninja (JSearch); según el proyecto base tiene un plan gratis de unas 200 búsquedas al mes. Sin esta clave solo funciona Remotive (trabajos remotos, casi todos de tecnología) y verás pocas ofertas útiles.

## Instalar
1. En esta página de GitHub haz clic en el botón verde **Code** y luego en **Download ZIP**.
2. Mueve el archivo descargado a Documentos, haz clic derecho → **Extraer todo...** → **Extraer**.
3. Abre la carpeta extraída. Haz clic en la barra de direcciones de arriba, escribe `powershell` y pulsa Enter. Se abre una ventana azul.
4. Copia y pega esto y pulsa Enter:
   ```
   .\scripts\install_windows.ps1 -Schedule
   ```
   (Si Windows dice que no se pueden ejecutar scripts, pega primero `Set-ExecutionPolicy -Scope Process Bypass` y Enter, y repite el paso.)
5. Se instalará todo solo (puede tardar varios minutos). Se abrirá el **Bloc de notas** con un archivo `.env`. Ahí pega tu clave junto a `ANTHROPIC_API_KEY=` (sin espacios ni comillas) y, si la tienes, la de JSearch junto a `JSEARCH_API_KEY=`. Guarda y cierra.

## Configurar tu búsqueda (una sola vez)
1. En la misma ventana azul escribe: `uv run python -m job_scout.app` y Enter. Se abre una página en tu navegador: sube tu hoja de vida y elige tu ciudad. Ciérrala cuando termine.
2. Abre con el Bloc de notas el archivo `data\candidate\focus.json`. Ahí están los cargos que buscará (en español, como aparecen en los avisos de tu país). Cámbialos por los tuyos. Lo primero que tengas ahí se busca primero; lo demás es tu «plan B».

## Usarlo cada día
- **Automático:** si usaste `-Schedule`, cada mañana a las 7:30 el agente busca y prepara todo (el computador debe estar encendido).
- **Hacerlo ahora:** en la ventana azul escribe `uv run python -m job_scout.tracker.daily`.
- **Ver tu panel:** escribe `uv run python -m job_scout.tracker.dashboard`. Se abre en tu navegador:
  - **Listas para revisar y aplicar:** ofertas con tu CV y tu carta ya preparados (carpeta `data\packs`). Revísalos, pulsa **Aplicar** y se abre la oferta; queda registrada sola.
  - **Para hacer seguimiento:** las que llevan 10 días sin respuesta.
  - Cuando te contesten, cambia el estado con el menú (Entrevista, Oferta, Rechazada).

## Qué debes saber
- **El agente nunca envía nada por ti.** Tú revisas y aplicas.
- Revisa siempre el CV y la carta: el agente verifica cada frase contra tu CV real, pero tú firmas lo que envías.
- Cada búsqueda gasta un poco de tu cuenta de API (el agente prepara máximo 3 paquetes al día).
- Tus datos (CV, ofertas, paquetes) se quedan en tu computador.
- Si una búsqueda falla, el panel lo muestra en rojo con el motivo.
