import re

files = ['index.html', 'landing.html']

mobile_menu_html = """
    <!-- Mobile Menu -->
    <div id="mobile-menu" class="hidden md:hidden bg-background/95 backdrop-blur-xl border-t border-white/10 absolute w-full shadow-2xl">
        <div class="flex flex-col p-6 gap-6">
            <a class="text-sm font-medium text-muted-foreground hover:text-primary transition-colors" href="#features">Características</a>
            <a class="text-sm font-medium text-muted-foreground hover:text-primary transition-colors" href="#editor">Editor</a>
            <a class="text-sm font-medium text-muted-foreground hover:text-primary transition-colors" href="#pricing">Precios</a>
            <a class="text-sm font-medium text-muted-foreground hover:text-primary transition-colors" href="#about">Acerca de</a>
            <a class="text-sm font-semibold text-foreground hover:text-primary transition-colors" href="dashboard.html">Iniciar Sesión</a>
            <a class="btn-primary text-sm flex items-center justify-center text-center py-3" href="dashboard.html">Comenzar Gratis</a>
        </div>
    </div>
</header>
"""

js_old = """        // Mobile Menu Toggle
        const mobileMenuBtn = document.getElementById('mobile-menu-btn');
        const mobileMenu = document.getElementById('mobile-menu');
        
        mobileMenuBtn.addEventListener('click', () => {
            mobileMenu.classList.toggle('hidden');
        });

        // Close mobile menu when clicking any link inside it
        const mobileLinks = mobileMenu.querySelectorAll('a');
        mobileLinks.forEach(link => {
            link.addEventListener('click', () => {
                mobileMenu.classList.add('hidden');
            });
        });"""

js_new = """        // Mobile Menu Toggle
        const mobileMenuBtn = document.getElementById('mobile-menu-btn');
        const mobileMenu = document.getElementById('mobile-menu');
        
        if (mobileMenuBtn && mobileMenu) {
            mobileMenuBtn.addEventListener('click', () => {
                mobileMenu.classList.toggle('hidden');
            });

            // Close mobile menu when clicking any link inside it
            const mobileLinks = mobileMenu.querySelectorAll('a');
            mobileLinks.forEach(link => {
                link.addEventListener('click', () => {
                    mobileMenu.classList.add('hidden');
                });
            });
        }"""

for f in files:
    try:
        with open(f, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # 1. Add mobile menu HTML
        if 'id="mobile-menu"' not in content:
            content = content.replace("</header>", mobile_menu_html)
        
        # 2. Make JS safe
        content = content.replace(js_old, js_new)
        
        with open(f, 'w', encoding='utf-8') as file:
            file.write(content)
        print(f"Fixed {f}")
    except Exception as e:
        print(f"Error fixing {f}: {e}")
