import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Update videoScrubber pointerdown
        scrubber_target = "videoScrubber.addEventListener('pointerdown', (e) => {"
        scrubber_replacement = """videoScrubber.addEventListener('pointerdown', (e) => {
                activeBlockId = null;
                if (typeof renderTimeline === 'function') renderTimeline();
                if (typeof updateDynamicButtonState === 'function') updateDynamicButtonState();"""
        
        content = content.replace(scrubber_target, scrubber_replacement)

        # 2. Update timelineRuler mousedown
        ruler_target = "timelineRuler.addEventListener('mousedown', (e) => {"
        ruler_replacement = """timelineRuler.addEventListener('mousedown', (e) => {
                activeBlockId = null;
                if (typeof renderTimeline === 'function') renderTimeline();
                if (typeof updateDynamicButtonState === 'function') updateDynamicButtonState();"""
        
        content = content.replace(ruler_target, ruler_replacement)

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Deselection logic added successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
