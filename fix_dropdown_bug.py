import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Fix default voice in single quotes
        content = content.replace("'es-ES-AlvaroNeural'", "'es-MX-JorgeNeural'")
        
        # Also fix the fallback in the custom dropdown init
        content = content.replace("vSelect.value || 'es-ES-AlvaroNeural'", "vSelect.value || 'es-MX-JorgeNeural'")

        # 2. Fix the initCustomDropdown bug
        old_func = """function initCustomDropdown(btnId, menuId, selectId, labelId, optionsData, defaultValue) {
                const btn = document.getElementById(btnId);
                const menu = document.getElementById(menuId);
                const select = document.getElementById(selectId);
                const label = document.getElementById(labelId);

                if (!btn) return;

                // Render options
                menu.innerHTML = optionsData.map(opt => `
                <div class="custom-option px-4 py-2 hover:bg-white/5 cursor-pointer transition-colors flex flex-col gap-1 border-b border-white/5 last:border-0" data-val="${opt.val}">
                    <div class="flex items-center justify-between">
                        <span class="font-label-md text-on-surface ${opt.val === defaultValue ? 'text-green-500' : ''}">${opt.title}</span>
                        ${opt.val === defaultValue ? '<div class="w-1.5 h-1.5 rounded-full bg-green-500"></div>' : ''}
                    </div>
                    <span class="text-[10px] text-on-surface-variant/70">${opt.sub}</span>
                </div>
            `).join('');

                // Toggle menu
                btn.addEventListener('click', (e) => {
                    e.preventDefault();
                    menu.classList.toggle('hidden');
                });

                // Handle selection
                menu.querySelectorAll('.custom-option').forEach(optEl => {
                    optEl.addEventListener('click', () => {
                        const val = optEl.getAttribute('data-val');
                        select.value = val;
                        label.textContent = optionsData.find(o => o.val === val).title;

                        // Dispatch change event to trigger existing app logic
                        select.dispatchEvent(new Event('change'));

                        // Re-render menu to update green dot
                        initCustomDropdown(btnId, menuId, selectId, labelId, optionsData, val);
                        menu.classList.add('hidden');
                    });
                });

                // Initial label set
                label.textContent = optionsData.find(o => o.val === defaultValue)?.title || optionsData[0].title;

                // Close when clicking outside
                document.addEventListener('click', (e) => {
                    if (!btn.contains(e.target) && !menu.contains(e.target)) {
                        menu.classList.add('hidden');
                    }
                });
            }"""

        new_func = """function initCustomDropdown(btnId, menuId, selectId, labelId, optionsData, defaultValue) {
                const btn = document.getElementById(btnId);
                const menu = document.getElementById(menuId);
                const select = document.getElementById(selectId);
                const label = document.getElementById(labelId);
                
                if(!btn) return;
                
                // Only attach structural listeners ONCE to avoid multiple firing bugs
                if (!btn.hasAttribute('data-initialized')) {
                    btn.addEventListener('click', (e) => {
                        e.preventDefault();
                        menu.classList.toggle('hidden');
                    });
                    
                    document.addEventListener('click', (e) => {
                        if (!btn.contains(e.target) && !menu.contains(e.target)) {
                            menu.classList.add('hidden');
                        }
                    });
                    
                    // Allow menu clicks to trigger selection
                    menu.addEventListener('click', (e) => {
                        const optEl = e.target.closest('.custom-option');
                        if (optEl) {
                            const val = optEl.getAttribute('data-val');
                            select.value = val;
                            label.textContent = optionsData.find(o => o.val === val).title;
                            
                            // Because original app doesn't have a change listener, we manually trigger updateActiveBlock if it exists
                            if (typeof activeBlockId !== 'undefined' && activeBlockId !== null) {
                                // Find the block and update its voice/rate directly
                                const block = blocks.find(b => b.id === activeBlockId);
                                if (block) {
                                    if (selectId === 'voiceSelect') block.voice = val;
                                    if (selectId === 'voiceRateSelect') block.rate = val;
                                }
                            }

                            // Re-render menu to update green dot
                            renderMenuOptions(val);
                            menu.classList.add('hidden');
                        }
                    });
                    btn.setAttribute('data-initialized', 'true');
                }
                
                function renderMenuOptions(currentVal) {
                    menu.innerHTML = optionsData.map(opt => `
                        <div class="custom-option px-4 py-2 hover:bg-white/5 cursor-pointer transition-colors flex flex-col gap-1 border-b border-white/5 last:border-0" data-val="${opt.val}">
                            <div class="flex items-center justify-between">
                                <span class="font-label-md text-on-surface ${opt.val === currentVal ? 'text-green-500' : ''}">${opt.title}</span>
                                ${opt.val === currentVal ? '<div class="w-1.5 h-1.5 rounded-full bg-green-500"></div>' : ''}
                            </div>
                            <span class="text-[10px] text-on-surface-variant/70">${opt.sub}</span>
                        </div>
                    `).join('');
                }

                // Initial render
                renderMenuOptions(defaultValue);
                label.textContent = optionsData.find(o => o.val === defaultValue)?.title || optionsData[0].title;
            }"""

        # Replace the old function with the new one
        # Note: the old function string in Python might have slight whitespace differences.
        # We will extract it using regex to be safe.
        
        pattern = re.compile(r'function initCustomDropdown\(btnId, menuId, selectId, labelId, optionsData, defaultValue\) \{.*?\}(?=\s*// Wait a bit to ensure elements exist)', re.DOTALL)
        content = pattern.sub(new_func, content)
        
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Dropdown bug and default voice fixed.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
