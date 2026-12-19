import re

def update_dashboard():
    with open('c:/Users/Hamt/Desktop/APP AUDIOCINE/dashboard.html', 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Fix gap
    content = content.replace('gap-gutter', 'gap-6')

    # 2. Add Delete Modal HTML before <!-- Success Toast Container -->
    delete_modal_html = """
    <!-- Delete Confirmation Modal -->
    <div class="fixed inset-0 z-[60] hidden opacity-0 transition-opacity duration-300 ease-out" id="delete-modal">
        <div class="absolute inset-0 bg-background/80 backdrop-blur-sm" id="delete-backdrop"></div>
        <div class="absolute inset-0 flex items-center justify-center p-4 pointer-events-none">
            <div class="bg-surface-container w-full max-w-sm rounded-xl border border-white/10 shadow-2xl pointer-events-auto transform scale-95 transition-transform duration-300 ease-out flex flex-col" id="delete-modal-content">
                <div class="p-lg flex flex-col items-center text-center">
                    <div class="w-16 h-16 rounded-full bg-red-500/10 flex items-center justify-center mb-4 text-red-500 border border-red-500/20">
                        <span class="material-symbols-outlined text-[32px]">delete_forever</span>
                    </div>
                    <h2 class="font-title-lg text-title-lg text-on-surface mb-2">¿Eliminar Proyecto?</h2>
                    <p class="font-label-md text-label-md text-on-surface-variant">Esta acción eliminará el proyecto permanentemente de tu base de datos y no se puede deshacer.</p>
                </div>
                <div class="p-md border-t border-white/10 flex justify-center gap-3 bg-surface-container-low/50 rounded-b-xl">
                    <button class="px-5 py-2.5 rounded-lg text-on-surface font-label-md hover:bg-white/5 transition-colors border border-outline-variant/30 flex-1" id="cancel-delete-btn">Cancelar</button>
                    <button class="px-5 py-2.5 rounded-lg bg-red-600 text-white font-label-md hover:bg-red-700 transition-colors flex-1 shadow-[0_0_15px_rgba(220,38,38,0.3)]" id="confirm-delete-btn">Eliminar</button>
                </div>
            </div>
        </div>
    </div>
    
    <!-- Success Toast Container -->"""
    
    content = content.replace("<!-- Success Toast Container -->", delete_modal_html)

    # 3. Modify loadProjects to add the trash button and its logic
    # We will replace the entire card creation logic
    
    old_card_logic = """                            const card = document.createElement('article');
                            card.className = 'cursor-pointer group bg-surface-container rounded-xl overflow-hidden border border-white/5 hover:border-primary/30 transition-all duration-300 hover:shadow-[0_8px_30px_rgb(0,0,0,0.4)] flex flex-col';
                            card.addEventListener('click', () => {
                                window.location.href = `editor.html?project=${doc.id}`;
                            });

                            let statusClass = 'bg-orange-500/10 text-orange-400 border border-orange-500/20';
                            let dotClass = 'bg-orange-400 animate-pulse';
                            if (proj.status === 'Listo para editar') {
                                statusClass = 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20';
                                dotClass = 'bg-emerald-400';
                            } else if (proj.status === 'Renderizado') {
                                statusClass = 'bg-blue-500/10 text-blue-400 border border-blue-500/20';
                                dotClass = 'bg-blue-400';
                            }

                            card.innerHTML = `
                                <div class="aspect-video w-full bg-gradient-to-br from-indigo-900/40 to-slate-900 relative overflow-hidden flex items-center justify-center">
                                    <span class="material-symbols-outlined text-4xl text-primary/40 group-hover:scale-110 transition-transform duration-500">movie</span>
                                </div>
                                <div class="p-md flex flex-col flex-1">
                                    <h3 class="font-title-lg text-title-lg text-on-surface mb-2 truncate">${proj.name || 'Proyecto sin nombre'}</h3>
                                    <div class="flex items-center justify-between mt-auto pt-4">
                                        <span class="font-label-md text-label-md text-on-surface-variant">${new Date(proj.createdAt?.seconds * 1000 || Date.now()).toLocaleDateString()}</span>
                                        <span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${statusClass}">
                                            <span class="w-1.5 h-1.5 rounded-full ${dotClass} mr-1.5"></span>
                                            ${proj.status}
                                        </span>
                                    </div>
                                </div>
                            `;
                            projectGrid.appendChild(card);"""

    new_card_logic = """                            const card = document.createElement('article');
                            card.className = 'cursor-pointer group bg-surface-container rounded-xl overflow-hidden border border-white/5 hover:border-primary/30 transition-all duration-300 hover:shadow-[0_8px_30px_rgb(0,0,0,0.4)] flex flex-col relative';
                            card.addEventListener('click', () => {
                                window.location.href = `editor.html?project=${doc.id}`;
                            });

                            let statusClass = 'bg-orange-500/10 text-orange-400 border border-orange-500/20';
                            let dotClass = 'bg-orange-400 animate-pulse';
                            if (proj.status === 'Listo para editar') {
                                statusClass = 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20';
                                dotClass = 'bg-emerald-400';
                            } else if (proj.status === 'Renderizado') {
                                statusClass = 'bg-blue-500/10 text-blue-400 border border-blue-500/20';
                                dotClass = 'bg-blue-400';
                            }

                            card.innerHTML = `
                                <button class="delete-project-btn absolute top-3 right-3 z-10 w-8 h-8 rounded-full bg-black/40 backdrop-blur-sm border border-white/10 flex items-center justify-center text-white/50 hover:text-emerald-400 hover:bg-emerald-400/10 hover:border-emerald-400/30 active:text-red-500 active:bg-red-500/20 active:border-red-500/50 transition-all duration-200" data-id="${doc.id}">
                                    <span class="material-symbols-outlined text-[18px]">delete</span>
                                </button>
                                <div class="aspect-video w-full bg-gradient-to-br from-indigo-900/40 to-slate-900 relative overflow-hidden flex items-center justify-center">
                                    <span class="material-symbols-outlined text-4xl text-primary/40 group-hover:scale-110 transition-transform duration-500">movie</span>
                                </div>
                                <div class="p-md flex flex-col flex-1">
                                    <h3 class="font-title-lg text-title-lg text-on-surface mb-2 truncate pr-6">${proj.name || 'Proyecto sin nombre'}</h3>
                                    <div class="flex items-center justify-between mt-auto pt-4">
                                        <span class="font-label-md text-label-md text-on-surface-variant">${new Date(proj.createdAt?.seconds * 1000 || Date.now()).toLocaleDateString()}</span>
                                        <span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium ${statusClass}">
                                            <span class="w-1.5 h-1.5 rounded-full ${dotClass} mr-1.5"></span>
                                            ${proj.status}
                                        </span>
                                    </div>
                                </div>
                            `;
                            
                            // Prevent click on trash from redirecting to editor
                            const deleteBtn = card.querySelector('.delete-project-btn');
                            deleteBtn.addEventListener('click', (e) => {
                                e.stopPropagation();
                                window.openDeleteModal(doc.id);
                            });
                            
                            projectGrid.appendChild(card);"""
                            
    content = content.replace(old_card_logic, new_card_logic)

    # 4. Add Delete Modal Logic
    # We'll inject it before "document.addEventListener('DOMContentLoaded', () => {" ends, or just add it to the global scope inside the script block.
    
    global_js = """
            // Delete Project Logic
            const deleteModal = document.getElementById('delete-modal');
            const deleteContent = document.getElementById('delete-modal-content');
            const deleteBackdrop = document.getElementById('delete-backdrop');
            const cancelDeleteBtn = document.getElementById('cancel-delete-btn');
            const confirmDeleteBtn = document.getElementById('confirm-delete-btn');
            let projectIdToDelete = null;

            window.openDeleteModal = (projectId) => {
                projectIdToDelete = projectId;
                deleteModal.classList.remove('hidden');
                setTimeout(() => {
                    deleteModal.classList.remove('opacity-0');
                    deleteContent.classList.remove('scale-95');
                    deleteContent.classList.add('scale-100');
                }, 50);
            };

            function closeDeleteModal() {
                deleteModal.classList.add('opacity-0');
                deleteContent.classList.remove('scale-100');
                deleteContent.classList.add('scale-95');
                setTimeout(() => {
                    deleteModal.classList.add('hidden');
                    projectIdToDelete = null;
                }, 300);
            }

            cancelDeleteBtn?.addEventListener('click', closeDeleteModal);
            deleteBackdrop?.addEventListener('click', closeDeleteModal);

            confirmDeleteBtn?.addEventListener('click', async () => {
                if (!projectIdToDelete || !auth.currentUser) return;
                
                const uid = auth.currentUser.uid;
                
                try {
                    // Change button state
                    confirmDeleteBtn.innerHTML = '<span class="material-symbols-outlined animate-spin text-[18px]">progress_activity</span>';
                    confirmDeleteBtn.disabled = true;
                    
                    await db.collection('usuarios').doc(uid).collection('proyectos').doc(projectIdToDelete).delete();
                    
                    closeDeleteModal();
                } catch (error) {
                    console.error("Error eliminando proyecto: ", error);
                    alert("Error eliminando proyecto: " + error.message);
                } finally {
                    confirmDeleteBtn.innerHTML = 'Eliminar';
                    confirmDeleteBtn.disabled = false;
                }
            });
            """

    # Inject right before the closing tag of the DOMContentLoaded callback
    end_script = "        });\n    </script>\n</body></html>"
    new_end_script = global_js + "\n" + end_script
    
    content = content.replace(end_script, new_end_script)

    with open('c:/Users/Hamt/Desktop/APP AUDIOCINE/dashboard.html', 'w', encoding='utf-8') as f:
        f.write(content)

if __name__ == "__main__":
    update_dashboard()
