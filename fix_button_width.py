from bs4 import BeautifulSoup
import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)
        
        soup = BeautifulSoup(html_part, 'html.parser')

        # 1. Reduce the width of the Add/Edit button from w-40 to w-28 (112px)
        add_btn = soup.find(id='add-block-btn')
        if add_btn:
            classes = add_btn.get('class', [])
            if 'w-40' in classes:
                classes.remove('w-40')
            if 'w-28' not in classes:
                classes.append('w-28')
            add_btn['class'] = classes

        # 2. Completely remove the "Exportar Audio" button from the DOM
        export_mp3_btn_top = soup.find(id='export-mp3-btn-top')
        if export_mp3_btn_top:
            export_mp3_btn_top.decompose()

        final_html = str(soup) + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("UI fixes applied: reduced button width to w-28 and removed export audio completely.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
