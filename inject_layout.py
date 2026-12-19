import re
import sys

def read_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return f.read()

def write_file(filepath, content):
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

new_main_content = """<main class="flex-grow">
    <!-- Hero Section -->
    <section id="hero" class="relative min-h-screen flex items-center grain-overlay overflow-hidden">
      <!-- Cinematic Background -->
      <div class="absolute inset-0 z-0">
        <img src="https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?q=80&w=2070&auto=format&fit=crop" alt="Dark cinematic film projection room" class="object-cover object-center w-full h-full"/>
        <div class="absolute inset-0 bg-gradient-to-r from-black/80 via-black/65 to-black/30"></div>
        <div class="absolute inset-0 bg-gradient-to-t from-background via-transparent to-background/40"></div>
      </div>
      <div class="absolute top-1/4 left-1/4 w-96 h-96 blob-primary opacity-60 pointer-events-none"></div>
      <div class="absolute bottom-1/3 right-1/3 w-80 h-80 blob-accent opacity-40 pointer-events-none"></div>
      
      <div class="relative z-10 w-full max-w-7xl mx-auto px-6 lg:px-8 pt-32 pb-20">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-16 lg:gap-24 items-center">
          <div class="flex flex-col gap-8">
            <div class="flex flex-col gap-6">
              <span class="section-label">
                <span class="w-6 h-px bg-accent inline-block align-middle mr-2"></span>Accesibilidad Cinematográfica con IA
              </span>
              <h1 class="font-display text-hero-xl font-black text-foreground leading-none">
                Cine para<br /><span class="italic font-light text-foreground/90">todos,</span><br /><span class="gold-text">sin límites.</span>
              </h1>
            </div>
            <p class="text-base lg:text-lg text-muted-foreground font-light leading-relaxed max-w-lg border-l-2 pl-5" style="border-color: var(--primary);">
              Genera audiodescripciones profesionales para películas y videos con IA de alta precisión. Editor integrado, cumplimiento normativo automático y procesamiento por lotes para universidades y productoras.
            </p>
            <div class="flex flex-col sm:flex-row gap-4">
              <a href="dashboard.html" class="btn-primary text-sm flex items-center justify-center gap-2">
                Comenzar Gratis
                <span class="material-symbols-outlined text-[16px]">arrow_forward</span>
              </a>
              <button class="btn-ghost text-sm flex items-center justify-center gap-2">
                <span class="material-symbols-outlined text-[16px]">play_circle</span>
                Ver Demo
              </button>
            </div>
            <div class="flex flex-wrap gap-8 pt-4">
              <div class="flex flex-col gap-1">
                  <span class="font-display text-2xl font-bold gold-text">98%</span>
                  <span class="text-xs tracking-widest uppercase text-muted-foreground font-medium">Precisión IA</span>
              </div>
              <div class="flex flex-col gap-1">
                  <span class="font-display text-2xl font-bold gold-text">3min</span>
                  <span class="text-xs tracking-widest uppercase text-muted-foreground font-medium">Por película</span>
              </div>
              <div class="flex flex-col gap-1">
                  <span class="font-display text-2xl font-bold gold-text">40+</span>
                  <span class="text-xs tracking-widest uppercase text-muted-foreground font-medium">Universidades</span>
              </div>
            </div>
          </div>
          <div class="hidden lg:flex justify-center items-center">
            <div class="animate-float-widget relative w-full max-w-md glass-card rounded-3xl overflow-hidden crimson-glow">
              <div class="flex items-center justify-between px-5 py-4 border-b border-white/10">
                <div class="flex items-center gap-3">
                  <div class="flex gap-1.5">
                    <span class="w-3 h-3 rounded-full bg-primary"></span>
                    <span class="w-3 h-3 rounded-full bg-accent"></span>
                    <span class="w-3 h-3 rounded-full bg-white/20"></span>
                  </div>
                  <span class="text-xs font-semibold tracking-wide text-muted-foreground uppercase">Editor AudescAI</span>
                </div>
                <span class="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <span class="animate-pulse-dot w-2 h-2 rounded-full bg-green-400 inline-block"></span>
                  Procesando
                </span>
              </div>
              <div class="px-5 py-8 space-y-4">
                 <div class="h-4 bg-white/10 rounded w-3/4 animate-pulse"></div>
                 <div class="h-4 bg-white/10 rounded w-1/2 animate-pulse"></div>
                 <div class="h-4 bg-white/10 rounded w-5/6 animate-pulse"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Editor Showcase -->
    <section id="editor" class="py-20 lg:py-32 px-6 lg:px-8 relative overflow-hidden bg-background">
      <div class="absolute inset-0 pointer-events-none">
        <div class="absolute top-1/2 left-0 w-80 h-80 blob-primary opacity-20 -translate-y-1/2"></div>
        <div class="absolute top-1/3 right-0 w-64 h-64 blob-accent opacity-20"></div>
      </div>
      <div class="max-w-7xl mx-auto">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-16 lg:gap-24 items-center">
          <div class="relative">
            <div class="rounded-3xl overflow-hidden shadow-2xl crimson-glow">
              <img src="https://images.unsplash.com/photo-1574717024653-61fd2cf4d44d?q=80&w=2070&auto=format&fit=crop" class="w-full h-auto object-cover" alt="Editor">
            </div>
          </div>
          <div class="flex flex-col gap-10">
            <div>
              <span class="section-label mb-4 block"><span class="w-6 h-px bg-accent inline-block align-middle mr-2"></span>Flujo de Trabajo</span>
              <h2 class="font-display text-section-xl font-black text-foreground">
                De la película<br /><span class="italic font-light">a la accesibilidad.</span>
              </h2>
            </div>
            <div class="flex flex-col gap-8">
              <div class="flex gap-6 group">
                <div class="flex-shrink-0 flex flex-col items-center">
                  <div class="w-10 h-10 rounded-xl flex items-center justify-center font-display font-black text-sm text-white" style="background: var(--primary);">01</div>
                </div>
                <div class="flex-1 pb-2">
                  <h4 class="font-display font-bold text-base text-foreground mb-2 group-hover:text-accent transition-colors duration-300">Sube tu película</h4>
                  <p class="text-sm text-muted-foreground font-light leading-relaxed">Arrastra tu archivo de video o conecta directamente.</p>
                </div>
              </div>
              <div class="flex gap-6 group">
                <div class="flex-shrink-0 flex flex-col items-center">
                  <div class="w-10 h-10 rounded-xl flex items-center justify-center font-display font-black text-sm text-muted-foreground border border-white/10">02</div>
                </div>
                <div class="flex-1 pb-2">
                  <h4 class="font-display font-bold text-base text-foreground mb-2 group-hover:text-accent transition-colors duration-300">La IA analiza y genera</h4>
                  <p class="text-sm text-muted-foreground font-light leading-relaxed">Nuestro motor analiza cada escena y genera audiodescripciones.</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
</main>"""

files_to_update = ['index.html', 'landing.html']

for file in files_to_update:
    try:
        content = read_file(file)
        new_content = re.sub(r'<main class="flex-grow">.*?</main>', new_main_content, content, flags=re.DOTALL)
        write_file(file, new_content)
        print(f"Injected new layout in {file}")
    except Exception as e:
        print(f"Error processing {file}: {e}")
