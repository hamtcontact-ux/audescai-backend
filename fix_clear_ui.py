import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Update the previously injected deselection logic
        old_logic = """activeBlockId = null;
                if (typeof renderTimeline === 'function') renderTimeline();
                if (typeof updateDynamicButtonState === 'function') updateDynamicButtonState();"""
        
        new_logic = """activeBlockId = null;
                if (typeof adText !== 'undefined' && adText) adText.value = '';
                if (typeof renderTimeline === 'function') renderTimeline();
                if (typeof updateDynamicButtonState === 'function') updateDynamicButtonState();"""
        
        content = content.replace(old_logic, new_logic)

        # Let's also make sure timelineCanvas click clears the UI
        old_canvas_logic = """activeBlockId = null;
                        renderTimeline();
                        updateDynamicButtonState();"""
                        
        new_canvas_logic = """activeBlockId = null;
                        if (typeof adText !== 'undefined' && adText) adText.value = '';
                        renderTimeline();
                        updateDynamicButtonState();"""
                        
        content = content.replace(old_canvas_logic, new_canvas_logic)

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("UI clear logic added to deselection.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
