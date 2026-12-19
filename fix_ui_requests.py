import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Fix timelinePlayhead reference by finding it dynamically in updatePlayheadUI
        content = content.replace(
            "timelinePlayhead.style.left = `${t * PX_PER_SEC}px`;", 
            "const ph = document.getElementById('timeline-playhead'); if(ph) ph.style.left = `${t * PX_PER_SEC}px`;"
        )
        
        # 2. Change "Nuevo Bloque" to "Añadir"
        content = content.replace("Nuevo Bloque", "Añadir")
        
        # 3. Hide resizer on Mobile AND Tablet (lg:flex hides it up to 1024px)
        # Previously I set it to `hidden md:flex`. Now I'll change it to `hidden lg:flex`.
        content = content.replace('<div id="video-resizer" class="hidden md:flex', '<div id="video-resizer" class="hidden lg:flex')
        # Just in case it's still missing the hidden class:
        content = content.replace('<div id="video-resizer" class="h-2', '<div id="video-resizer" class="hidden lg:flex h-2')
        
        # 4. Hide Configuración button globally
        # The config button is usually `<button ... id="config-btn">`
        # Let's add 'hidden' to its class
        content = content.replace('id="config-btn"', 'id="config-btn" style="display: none !important;"')

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Applied user feedback fixes.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
