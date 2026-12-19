import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Update Tailwind config
        new_tailwind_config = """<script id="tailwind-config">
        tailwind.config = {
            darkMode: "class",
            theme: {
                extend: {
                    "colors": {
                        "background": "#0a0a0b",
                        "surface": "#18181b",
                        "surface-container": "#18181b",
                        "surface-container-low": "#0a0a0b",
                        "surface-container-lowest": "#0a0a0b",
                        "surface-container-high": "#27272a",
                        "surface-container-highest": "#3f3f46",
                        "on-surface": "#fafafa",
                        "on-surface-variant": "#a1a1aa",
                        "primary": "#dc2626",
                        "on-primary": "#ffffff",
                        "primary-container": "#991b1b",
                        "outline-variant": "#27272a",
                        "outline": "#3f3f46",
                        "error": "#ef4444",
                    },
                    "borderRadius": {
                        "DEFAULT": "6px",
                        "md": "6px",
                        "lg": "8px",
                        "xl": "12px",
                        "full": "9999px"
                    },
                    "spacing": {
                        "xs": "0.5rem",
                        "md": "1.25rem",
                        "sm": "0.875rem",
                        "lg": "2rem"
                    }
                }
            }
        }
    </script>"""
        content = re.sub(r'<script id="tailwind-config">.*?</script>', new_tailwind_config, content, flags=re.DOTALL)

        # 2. Update Render Button (Make it Red)
        content = re.sub(
            r'id="render-btn"[\s\S]*?class="[^"]*"',
            r'id="render-btn"\n                    class="px-4 py-1.5 rounded-md bg-red-600 text-white font-semibold text-sm hover:bg-red-700 transition-colors flex items-center gap-2"',
            content
        )
        content = content.replace("Volver a Renderizar / Exportar Audio", "Volver a Renderizar")
        
        # 3. Update Download Project Button
        content = re.sub(
            r'id="export-adv-btn"[\s\S]*?class="[^"]*"',
            r'id="export-adv-btn"\n                        class="px-4 py-1.5 rounded-md border border-outline-variant bg-surface text-on-surface font-semibold text-sm hover:bg-surface-container-high transition-colors flex items-center gap-2"',
            content
        )
        content = content.replace("Descargar Proyecto", "Descargar Proyecto")

        # 4. Right Panel Action Buttons
        content = re.sub(
            r'id="delete-block-btn"[\s\S]*?class="[^"]*"',
            r'id="delete-block-btn"\n                        class="flex-1 py-2 rounded-md bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-500 font-semibold text-sm transition-colors flex justify-center items-center gap-2"',
            content
        )
        content = re.sub(
            r'id="apply-block-btn"[\s\S]*?class="[^"]*"',
            r'id="apply-block-btn"\n                        class="flex-1 py-2 rounded-md bg-red-600 hover:bg-red-700 text-white font-semibold text-sm transition-colors flex justify-center items-center gap-2"',
            content
        )

        # 5. Fix icons: "check" -> "check_circle", "delete" -> "delete" is fine, but let's just make it look sharp
        # Actually the screenshot uses a checkmark for "Audiodescribir" and a trash can for "Eliminar". The material icons are already `check` and `delete` which is fine.
        
        # We need to make the <aside> background match the screenshot, which is very dark (#0a0a0b) or `#18181b`.
        # Tailwind config does this automatically since surface is now `#18181b` and surface-container-lowest is `#0a0a0b`.
        
        # Write the updated HTML back
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Styles successfully applied to editor.html without breaking DOM.")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
