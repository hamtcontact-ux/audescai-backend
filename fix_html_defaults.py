import re

def main():
    try:
        with open('editor.html', 'r', encoding='utf-8') as f:
            content = f.read()

        # 1. Swap headers
        header_video = re.search(r'(<div[^>]*>\s*<span[^>]*>movie</span>\s*<span[^>]*>Video Principal</span>\s*</div>)', content)
        header_audio = re.search(r'(<div[^>]*>\s*<div class="flex items-center justify-between">\s*<div class="flex items-center gap-sm text-primary">\s*<span[^>]*>record_voice_over</span>\s*<span[^>]*>Audios \(IA\)</span>\s*</div>.*?</div>\s*</div>)', content, re.DOTALL)
        
        if header_video and header_audio:
            # We want audio then video
            new_headers = header_audio.group(1) + '\n' + header_video.group(1)
            # Find the full block containing both in order
            combined_headers = header_video.group(1) + r'\s*' + re.escape(header_audio.group(1))
            # Just replace them manually
            content = content.replace(header_video.group(1), "%%VIDEO_HEADER%%")
            content = content.replace(header_audio.group(1), "%%AUDIO_HEADER%%")
            # Now put them back swapped
            content = content.replace("%%VIDEO_HEADER%%", header_audio.group(1))
            content = content.replace("%%AUDIO_HEADER%%", header_video.group(1))

        # 2. Swap canvas tracks
        track_video = re.search(r'(<div class="h-16[^>]*>.*?id="timeline-video-block".*?</div>\s*</div>\s*</div>)', content, re.DOTALL)
        track_audio = re.search(r'(<div class="h-24[^>]*id="timeline-audio-track"[^>]*>.*?</div>)', content, re.DOTALL)
        
        if track_video and track_audio:
            content = content.replace(track_video.group(1), "%%VIDEO_TRACK%%")
            content = content.replace(track_audio.group(1), "%%AUDIO_TRACK%%")
            # Now put them back swapped
            content = content.replace("%%VIDEO_TRACK%%", track_audio.group(1))
            content = content.replace("%%AUDIO_TRACK%%", track_video.group(1))

        # 3. Replace hardcoded HTML Alvaro with Jorge
        content = content.replace('<option value="es-ES-AlvaroNeural">es-ES-AlvaroNeural</option>', '<option value="es-MX-JorgeNeural">es-MX-JorgeNeural</option>')
        content = content.replace('es-ES-AlvaroNeural - Voz Masculina...', 'es-MX-JorgeNeural - Voz Masculina (México)')
        content = content.replace('Escuchando demo de es-ES-AlvaroNeural...', 'Escuchando demo de es-MX-JorgeNeural...')

        with open('editor.html', 'w', encoding='utf-8') as f:
            f.write(content)
            
        print("Swapped tracks and updated HTML defaults.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
