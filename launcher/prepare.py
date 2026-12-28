"""Offline build backend for the Windows launcher. Uses only the unpacked kit."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

APP = Path(__file__).resolve().parent
ROOT = APP / 'project'
KIT = APP / 'kit'
CC = APP / 'cc' / 'bin'
CONFIG = json.loads((APP / 'edition.json').read_bytes())
KEY = CONFIG['key']
sys.path.insert(0, str(ROOT / 'tools'))


def progress(percent, status):
    print(f'@{percent} {status}', flush=True)


def run(args, where, timeout=180):
    result = subprocess.run([str(x) for x in args], cwd=where, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=timeout)
    if result.returncode:
        print(result.stdout.decode('utf-8', 'replace')[-4000:], flush=True)
        raise RuntimeError(f'{Path(args[0]).name} returned {result.returncode}')


def resource(path, is32):
    target = 'i686-w64-mingw32-windres.exe' if is32 else 'windres.exe'
    run([CC / target, '-i', path.name, '-O', 'coff', '-o', 'player-icon.o'], path.parent)
    return path.with_name('player-icon.o')


def compile_units(work, flags, sources, exe, res, link):
    # Serial by design. The largest source files contain hundreds of translated routines.
    obj = work / 'objects'
    obj.mkdir()
    objects = []
    for i, src in enumerate(sources):
        progress(36 + i * 52 // len(sources), f'Compiling {i + 1} of {len(sources)}')
        unit = obj / f'unit{i}.o'
        run([*flags, '-c', src, '-o', unit], obj)
        objects.append(unit)
    progress(89, 'Linking the Windows player')
    run([flags[0], '-fuse-ld=lld', '-mwindows', '-o', exe, *objects, res,
         '-Wl,--no-insert-timestamp,--dynamicbase,--nxcompat', *link], obj)
    return objects


def build32(work):
    import winbuild as wb
    report = json.loads((work / 'translation.json').read_bytes())
    generated = wb.check_translation(work, report)
    gen, play = work / 'gen', work / 'play'
    native, runtime = KIT / 'runtime/native32', KIT / 'runtime/recomp32'
    flags = [CC / 'i686-w64-mingw32-clang.exe', '-std=gnu11', '-O0', '-fms-extensions',
             '-fasm-blocks', '-fno-omit-frame-pointer', '-ffp-contract=off',
             '-DRECOMP_TRACE', '-DRECOMP_FLAT_MEMORY', '-I', native, '-I', runtime, '-I', gen]
    sources = [native / 'modules32.c', runtime / 'image_loader.c', runtime / 'recomp_trace.c',
               gen / 'dispatch.c', ROOT / 'win32/host.c']
    icon = CONFIG['icon']
    rc = work / 'game.rc'
    text = '1 ICON "inputs/' + icon + '"\n'
    if KEY == 'voc':
        sources.extend([native / 'native32.c', *generated])
        (work / 'help.bin').write_bytes(wb.pack_help((work / 'inputs' / wb.HELP).read_bytes()))
        text += (ROOT / 'win32/help.rc').read_text(encoding='ascii')
    else:
        sources.append(ROOT / 'win32/atlas.c')
        for group in generated.values():
            sources.extend(group)
    rc.write_text(text, encoding='ascii')
    libs = 'user32 advapi32 gdi32 winmm shell32 ole32 comdlg32 version'
    link = ['-Wl,--image-base,0x58000000,--stack,262144', *['-l' + lib for lib in libs.split()]]
    objects = compile_units(work, flags, sources, play / wb.GAME, resource(rc, True), link)
    wb.write_receipt(work, report, objects)


def build64(work):
    import build
    import pefile
    play, src = work / 'play', ROOT / 'src'
    lift = build.lift_game(KIT, work, play)
    host = KIT / 'runtime/win16/host'
    flags = [CC / 'clang.exe', '-std=gnu11', '-fms-extensions', '-ffp-contract=off',
             '-D_CRT_SECURE_NO_WARNINGS', '-DRECOMP_DATA_DIR="game"', '-DRECOMP_GAME_DIR="game"',
             '-DRECOMP_IMAGE_PATH="mem_image.bin"', '-O0', '-Wno-incompatible-library-redeclaration']
    flags.extend('-I' + str(folder) for folder in (host.parent, host, src, lift / 'runtime'))
    sources = [f for d in (host, src, lift / 'src') for f in sorted(d.glob('*.c'))]
    rc = work / 'game.rc'
    rc.write_text('1 ICON "play/game/AB3.ICO"\n', encoding='ascii')
    libs = 'user32 gdi32 advapi32 winmm shell32 comdlg32 ole32 msimg32 comctl32 version'
    link = ['-Wl,--stack,33554432', *['-l' + lib for lib in libs.split()]]
    exe = play / CONFIG['game']
    compile_units(work, flags, sources, exe, resource(rc, False), link)
    with pefile.PE(str(exe), fast_load=True) as pe:
        build.require(pe.FILE_HEADER.Machine == 0x8664 and pe.OPTIONAL_HEADER.Subsystem == 2,
                      'Expected a Windows x64 player')


def prepare(image, work):
    if work.exists() or any((p / '.git').exists() for p in work.parents):
        raise ValueError('Choose a fresh directory outside source control.')
    if not image.is_file() or image.stat().st_size != CONFIG['size']:
        raise ValueError('This image does not match the supported disc size.')
    if KEY == 'alg':
        import build
        build.unpack(image, work / 'play/game')
        progress(21, 'Translating six Win16 code segments')
        build64(work)
    else:
        import importlib
        game = importlib.import_module({'pa': 'prealgebra', 'rb': 'reading', 'voc': 'vocab'}[KEY])
        game.stage(image, work)
        progress(21, 'Translating the original Windows program')
        if KEY == 'rb':
            game.translate(KIT, work, prepared=True)
        else:
            game.translate(KIT, work)
        progress(34, 'Verifying the translated code')
        build32(work)
    play = work / 'play'
    progress(95, 'Checking player files')
    for name in ['LICENSE', 'NOTICE']:
        if (KIT / name).is_file():
            shutil.copyfile(KIT / name, play / ('PCRecomp-' + name + '.txt'))
    # Keep a record of this exact clean installation. Saves are created later.
    files = []
    for path in sorted(play.rglob('*')):
        if path.is_file():
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            files.append(digest + '  ' + path.relative_to(play).as_posix())
    (work / 'player.sha256').write_text('\n'.join(files) + '\n', encoding='utf-8', newline='\n')
    progress(98, 'Finishing installation')


if __name__ == '__main__':
    try:
        prepare(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).resolve())
    except Exception as error:
        print('Setup failed:', error, file=sys.stderr, flush=True)
        raise
