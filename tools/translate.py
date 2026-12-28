"""Use the pinned PCRecomp decoder and C writer on a bounded set of functions."""
from pathlib import Path
from types import SimpleNamespace
import sys


def main():
    source, output, catalog, mode = sys.argv[1:]
    sys.path.insert(0, str(Path.cwd()))
    from tools.lift import translator as tr
    from disasm32 import Disassembler
    info, raw, iat = tr.load_pe(source)
    engine = Disassembler(raw, info.image_base, info.sections)
    start = info.image_base + info.entry_point_rva
    # No raw-byte prologue scan. Follow at most two direct calls from each
    # seed. Include the game's exported callbacks, which the CRT cannot see.
    todo = {start}
    if mode == "exports":
        todo.update(info.image_base + e.rva for e in info.exports
                    if e.rva and engine.is_code_address(info.image_base + e.rva))
    print(f"[*] Starting with {len(todo)} code entries")
    refs = {}
    for _ in range(1 if mode == "entry" else 3):
        following = set()
        for address in sorted(todo - refs.keys()):
            fn = engine.disassemble_function(address, iat)
            if not fn or not fn.blocks:
                raise ValueError(f"No body for {address:#x}")
            # The pinned catalog writer needs only len(blocks). A range avoids
            # retaining Capstone objects for thousands of decoded instructions.
            refs[address] = SimpleNamespace(
                address=address, name=fn.name, size=fn.size, blocks=range(len(fn.blocks)),
                num_instructions=fn.num_instructions, is_thunk=fn.is_thunk,
                calls_to=set(fn.calls_to),
            )
            following.update(fn.calls_to)
            del fn
        todo = following
    tr.generate_function_list(refs, catalog)

    # Supply the ordinary lifter with one fully decoded function at a time.
    # Keep this adaptation local to this short-lived translator process.
    class StreamingLifter(tr.Lifter):
        def lift_function(self, ref):
            fn = engine.disassemble_function(ref.address, iat)
            if (fn is None or fn.num_instructions != ref.num_instructions
                    or fn.size != ref.size or fn.calls_to != ref.calls_to):
                raise ValueError(f"Discovery mismatch at {ref.address:#x}")
            return super().lift_function(fn)

    tr.Lifter = StreamingLifter
    tr.generate_recomp_files(refs, iat, output, split_size=128)


if __name__ == "__main__":
    main()
