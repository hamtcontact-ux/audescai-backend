import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Fix timelineRuler
        content = content.replace("/* timelineRuler ya está declarado globalmente en DOMContentLoaded */", "const timelineRuler = document.getElementById('timeline-ruler');", 1)
        content = content.replace("/* timelineRuler ya está declarado globalmente en DOMContentLoaded */", "")

        # Fix timelineCanvas
        content = content.replace("/* timelineCanvas ya está declarado globalmente en DOMContentLoaded */", "const timelineCanvas = document.getElementById('timeline-canvas');", 1)
        content = content.replace("/* timelineCanvas ya está declarado globalmente en DOMContentLoaded */", "")

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Restored missing declarations.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
