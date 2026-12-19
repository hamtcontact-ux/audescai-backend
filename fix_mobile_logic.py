def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        split_marker = '<!-- Rendering Overlay -->'
        html_part, script_part = content.split(split_marker, 1)

        # 1. Hide resizer on mobile
        html_part = html_part.replace('<div id="video-resizer" class="h-2', '<div id="video-resizer" class="hidden md:flex h-2')
        
        # 2. Prevent mobile sidebar opening automatically
        script_part = script_part.replace(
            "editSidebar.classList.remove('hidden');",
            "if (window.innerWidth >= 768) { editSidebar.classList.remove('hidden'); }"
        )

        # 3. Dynamic "Nuevo Bloque" -> "Editar Bloque" logic
        js_injection = """
        // --- DYNAMIC ADD/EDIT BUTTON LOGIC ---
        setTimeout(() => {
            const originalAddBtn = document.getElementById('add-block-btn');
            if (originalAddBtn) {
                const addBtn = originalAddBtn.cloneNode(true);
                originalAddBtn.parentNode.replaceChild(addBtn, originalAddBtn);
                
                addBtn.addEventListener('click', () => {
                    if (window.blockUnderPlayhead) {
                        // Edit mode: force open the sidebar even on mobile!
                        if (typeof selectBlock === 'function') {
                            selectBlock(window.blockUnderPlayhead.id);
                        }
                        const editSidebar = document.getElementById('editSidebar');
                        if (editSidebar) {
                            editSidebar.classList.remove('hidden');
                        }
                    } else {
                        // Create mode
                        if (typeof crearNuevoBloque === 'function') {
                            crearNuevoBloque();
                        }
                    }
                });

                const video = document.getElementById('main-video');
                if (video) {
                    video.addEventListener('timeupdate', () => {
                        const t = video.currentTime;
                        if (typeof blocks !== 'undefined') {
                            const block = blocks.find(b => t >= b.start && t <= b.end);
                            if (block) {
                                window.blockUnderPlayhead = block;
                                addBtn.innerHTML = '<span class="material-symbols-outlined text-[16px]">edit</span>Editar Bloque';
                                addBtn.classList.remove('bg-red-600', 'hover:bg-red-700');
                                addBtn.classList.add('bg-blue-600', 'hover:bg-blue-700');
                            } else {
                                window.blockUnderPlayhead = null;
                                addBtn.innerHTML = '<span class="material-symbols-outlined text-[16px]">add</span>Nuevo Bloque';
                                addBtn.classList.remove('bg-blue-600', 'hover:bg-blue-700');
                                addBtn.classList.add('bg-red-600', 'hover:bg-red-700');
                            }
                        }
                    });
                }
            }
        }, 1000);
        // --- END DYNAMIC BUTTON LOGIC ---
        """

        script_part = script_part.replace('</script>', js_injection + '\n</script>')

        final_html = html_part + split_marker + script_part
        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(final_html)
            
        print("Mobile and dynamic button logic applied successfully.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
