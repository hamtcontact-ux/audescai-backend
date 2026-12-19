from bs4 import BeautifulSoup

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)
        
        soup = BeautifulSoup(html_part, 'html.parser')

        # 1. Ensure the Add/Edit button has a fixed width so adjacent buttons don't move
        add_btn = soup.find(id='add-block-btn')
        if add_btn:
            classes = add_btn.get('class', [])
            if 'w-40' not in classes:  # 160px is safe for "Editar Bloque"
                classes.append('w-40')
            add_btn['class'] = classes

        # 2. Hide "Exportar Audio" button completely
        export_mp3_btn = soup.find(id='export-mp3-btn-top')
        if export_mp3_btn:
            export_mp3_btn['style'] = "display: none !important;"

        # 3. Rename "Descargar Proyecto" to "Exportar"
        export_adv_btn = soup.find(id='export-adv-btn')
        if export_adv_btn:
            # The button contains an icon span and text. We preserve the span.
            icon_span = export_adv_btn.find('span')
            export_adv_btn.clear()
            if icon_span:
                export_adv_btn.append(icon_span)
            export_adv_btn.append(" Exportar")

        final_html = str(soup) + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("UI fixes applied: fixed width button, removed export audio, renamed download to export.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
