import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # Find the injected block
        start_marker = '// --- NUEVAS FUNCIONES UI ---'
        end_marker = '</script>'
        
        if start_marker not in content:
            print("Start marker not found.")
            return

        # Split content to extract the injected block
        before_injected, injected_and_end = content.split(start_marker, 1)
        injected_block, after_script = injected_and_end.split(end_marker, 1)
        
        # Now injected_block contains all my previously added code
        # We need to remove the old dynamic button logic inside it
        dynamic_start = '// --- DYNAMIC ADD/EDIT BUTTON LOGIC ---'
        dynamic_end = '// --- END DYNAMIC BUTTON LOGIC ---'
        
        if dynamic_start in injected_block and dynamic_end in injected_block:
            part1 = injected_block.split(dynamic_start)[0]
            part2 = injected_block.split(dynamic_end)[1]
            injected_block = part1 + part2

        # Write the NEW dynamic logic
        new_dynamic_logic = """
        // --- NEW DYNAMIC BUTTON LOGIC ---
        const originalAddBtn = document.getElementById('add-block-btn');
        if (originalAddBtn) {
            const addBtn = originalAddBtn.cloneNode(true);
            originalAddBtn.parentNode.replaceChild(addBtn, originalAddBtn);
            
            function updateDynamicButtonState() {
                if (!addBtn) return;
                
                // Check if playhead crosses a block
                const t = mainVideo.currentTime;
                const blockUnderPlayhead = blocks.find(b => t >= b.start && t <= b.end);
                
                // Check if a block is active (clicked)
                const clickedBlock = activeBlockId ? blocks.find(b => b.id === activeBlockId) : null;
                
                const targetBlock = clickedBlock || blockUnderPlayhead;
                
                if (targetBlock) {
                    window.blockToEdit = targetBlock;
                    addBtn.innerHTML = '<span class="material-symbols-outlined text-[16px]">edit</span>Editar Bloque';
                    addBtn.classList.remove('bg-red-600', 'hover:bg-red-700');
                    addBtn.classList.add('bg-blue-600', 'hover:bg-blue-700');
                } else {
                    window.blockToEdit = null;
                    addBtn.innerHTML = '<span class="material-symbols-outlined text-[16px]">add</span>Nuevo Bloque';
                    addBtn.classList.remove('bg-blue-600', 'hover:bg-blue-700');
                    addBtn.classList.add('bg-red-600', 'hover:bg-red-700');
                }
            }
            
            addBtn.addEventListener('click', () => {
                if (window.blockToEdit) {
                    // Edit mode
                    selectBlock(window.blockToEdit.id);
                    const editSidebar = document.getElementById('editSidebar');
                    if (editSidebar) {
                        editSidebar.classList.remove('hidden');
                    }
                } else {
                    // Create mode
                    crearNuevoBloque();
                }
            });

            // Hook into timeupdate to change button state
            mainVideo.addEventListener('timeupdate', updateDynamicButtonState);
            
            // Also need to hook into selectBlock
            const originalSelectBlock = selectBlock;
            selectBlock = function(id, skipRender = false) {
                originalSelectBlock(id, skipRender);
                updateDynamicButtonState();
            };
            
            // Unselect on timeline click if no block is clicked (optional, but good for UI)
            const timelineCanvas = document.getElementById('timeline-canvas');
            if (timelineCanvas) {
                timelineCanvas.addEventListener('click', (e) => {
                    if (e.target.id === 'timeline-canvas' || e.target.id === 'timeline-audio-track') {
                        activeBlockId = null;
                        renderTimeline();
                        updateDynamicButtonState();
                    }
                });
            }
        }
        // --- END NEW DYNAMIC BUTTON LOGIC ---
        """

        # Combine old injected UI code with new dynamic logic
        full_injected_code = start_marker + injected_block + new_dynamic_logic

        # Now insert full_injected_code RIGHT BEFORE `}); // DOMContentLoaded`
        dom_content_loaded_marker = '}); // DOMContentLoaded'
        if dom_content_loaded_marker not in before_injected:
            print("Error: Could not find DOMContentLoaded marker.")
            return

        new_content = before_injected.replace(
            dom_content_loaded_marker, 
            full_injected_code + '\n' + dom_content_loaded_marker
        )
        
        # Put the end script tag back
        final_html = new_content + '\n</script>' + after_script
        
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("Moved UI code inside closure and updated dynamic logic.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
