import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Fix the syntax error in injected script by removing redundant 'const' declarations
        content = content.replace("const timelineRuler = document.getElementById('timeline-ruler');", "/* timelineRuler ya está declarado globalmente en DOMContentLoaded */")
        content = content.replace("const timelineCanvas = document.getElementById('timeline-canvas');", "/* timelineCanvas ya está declarado globalmente en DOMContentLoaded */")
        content = content.replace("const resizer = document.getElementById('video-resizer');", "let resizer = document.getElementById('video-resizer');")

        # 2. Hide the Timing Inputs section in the Sidebar
        # We find the specific gap-sm div under Timing Inputs
        content = content.replace('<!-- Timing Inputs -->\n<div class="flex items-center gap-sm">', '<!-- Timing Inputs -->\n<div class="flex items-center gap-sm hidden">')

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Syntax errors fixed and timing inputs hidden.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
