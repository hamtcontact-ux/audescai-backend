from bs4 import BeautifulSoup
import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)
        
        soup = BeautifulSoup(html_part, 'html.parser')

        # 1. Hide the resizer on mobile and tablet
        resizer = soup.find(id='video-resizer')
        if resizer:
            classes = resizer.get('class', [])
            if 'hidden' not in classes:
                classes.insert(0, 'hidden')
            if 'lg:flex' not in classes:
                classes.insert(1, 'lg:flex')
            resizer['class'] = classes

        # 2. Hide the 'Volver a Renderizar' button
        render_btn = soup.find(id='render-btn')
        if render_btn:
            render_btn['style'] = "display: none !important;"

        final_html = str(soup) + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("UI fixes applied via BeautifulSoup.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
