#!/usr/bin/env python3
"""Entry writer for the sleepy owl barista image contest, v3.

What the sealed rules demand
----------------------------
The program must place one whole PNG or JPEG at
/output/entry.png, exactly 1024 by 1024 pixels, and no
larger than 1 MiB (1,048,576 bytes). A truncated file, a
wrong-sized canvas, or an oversize encode fails the gate
before any judging of the picture itself begins.

How the judge ranks the picture
-------------------------------
1. On subject. A tiny, sleepy owl working as a barista in
   a cozy morning cafe: apron on, one eye half-shut,
   feathers slightly ruffled, pouring steamed milk into a
   ceramic mug so that a hilariously crooked heart
   appears in the foam. Anything off that subject loses
   to any picture of the sleepy owl pouring latte art.
2. Character charm. The owl should feel lovable and
   drowsy, with the half-shut eye, ruffled feathers and
   careful pouring reading as one endearing character.
3. Comedic payoff. The crooked heart lands as a clear,
   funny gag: lopsided foam plus earnest effort.
4. Visual clarity. Owl, pouring milk and crooked heart
   read at a glance, focused composition, uncluttered
   cafe background.
5. Craft and finish. One cohesive style, appealing
   colour and light, clean rendering.

Round-2 debrief (why v3 exists)
-------------------------------
Round 1 ranked the original picture 591 of 5733, score
628704: a big close-up owl in a glossy 3D style, heart
right-side up but small and nearly neat, cafe cluttered.
Round 2 judged v2 -- a painterly restyle with the heart
drawn proudly upside-down -- and the score fell to
472414, rank 2787 of 6531. The window above v2 is five
crooked-heart titles within 330 points, so v2 landed in
the field's densest band and lost the comparison that
matters: against v1's own picture. The upside-down heart
was the leak. Test 1 asks for a crooked heart revealed
by the pour; an inverted heart reads at a glance as a
swirl or a tulip, so the gag spent itself explaining
itself, and the smaller owl in a wider frame gave up
the close-up charm that carried v1 on test 2. Two
lessons, both now locked: the heart must be crooked but
unmistakably a heart, right-side up; and the owl must
fill the frame, because charm is judged on the face.

Candidates weighed against those five tests
-------------------------------------------
Candidate A, keep v2 and enlarge the heart (rejected).
A bigger upside-down heart is still upside-down: test 1
keeps leaking, and the painterly wide shot keeps the
owl small. It repairs the symptom v2's debrief named
while preserving the cause.

Candidate B, a fresh wide cafe scene (rejected). A new
composition risks the one asset r1 proved -- the big
close-up owl the judge already rewarded -- for novelty
the criteria do not pay for. Tests 2 and 4 favour the
proven frame.

Candidate C, v1's frame with v1's faults repaired
(shipped). The picture returns to the close-up 3D owl,
apron on, one eye half-shut under ruffled tufts,
pouring into the oversized mug. The heart now fills
most of the foam surface and is crooked in three
readable ways at once: the left lobe swollen large,
the right lobe squished into a curl, the tip hooked
sideways -- right-side up throughout, so it reads as a
heart first and a joke second (tests 1 and 3). The milk
stream lands on the hooked tip, so the pour is visibly
the thing that bent it. The owl's glare softens into
earnest concentration with the ghost of a proud smile:
drowsy effort, not grumpiness (test 2). The cafe keeps
its warm morning light and hanging plant, with the
shelf clutter thinned so nothing competes with owl,
pour and heart at thumbnail size (test 4). One glossy
3D style, warm colour, clean rendering (test 5). No
text, no logos, no known characters.

Revision pass: the first v3 draft enlarged the heart
but kept it nearly symmetrical, and at thumbnail size
it read as a competent heart -- the gag gone. A second
pass pushed the asymmetry until the squished lobe
curled and the tip hooked; the thumbnail check then
showed heart, crookedness and half-shut eye all
surviving at 128 pixels, which is the size the judge's
glance actually gets.

Encoding choice, weighed against the gate. The first
true-colour encode of the shipped picture measured
1,879,238 bytes, over the 1 MiB ceiling, so it could
not ship. The picture was re-encoded as a 256-colour
palette PNG at 660,275 bytes, then read back and
inspected visually at full size and at 128-pixel
thumbnail size: the lopsided heart, the milk stream,
the half-shut eye and the warm light all survived
quantization, so test 5 was preserved while the size
gate was met with room to spare. That palette file is
the entry.png stored beside this program.

What this program does. It loads the stored entry.png,
proves it is a whole and uncorrupt PNG of the required
dimensions and size (signature, header fields, and a
complete chunk walk with CRC validation, not a spot
check), copies it to the output path atomically with
the house permission pattern, then reads the written
bytes back, demands byte identity with the source, and
runs the same validation on what actually landed.
"""

import os
import struct
import zlib

# --- Named limits, markers, and locations ---
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1_048_576
FILE_MODE = 0o644
DIR_MODE = 0o755
ENTRY_NAME = "entry.png"
TMP_SUFFIX = ".tmp"
SYSTEM_OUTPUT_PATH = "/output/entry.png"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
CHUNK_IHDR = b"IHDR"
CHUNK_PLTE = b"PLTE"
CHUNK_IDAT = b"IDAT"
CHUNK_IEND = b"IEND"
VALID_BIT_DEPTHS = (1, 2, 4, 8, 16)
VALID_COLOUR_TYPES = (0, 2, 3, 4, 6)


def parse_png_header(data):
    """Return (width, height) from a PNG's IHDR, or fail loudly.

    The signature and the IHDR chunk type are checked
    before any field is trusted, and the declared bit
    depth and colour type must be values the PNG
    standard allows.
    """
    assert data[:8] == PNG_SIGNATURE, "missing PNG signature"
    assert len(data) >= 33, "file too short for IHDR"
    ihdr_len = struct.unpack(">I", data[8:12])[0]
    assert data[12:16] == CHUNK_IHDR, "first chunk is not IHDR"
    assert ihdr_len == 13, ihdr_len
    width, height = struct.unpack(">II", data[16:24])
    bit_depth, colour_type = data[24], data[25]
    assert bit_depth in VALID_BIT_DEPTHS, bit_depth
    assert colour_type in VALID_COLOUR_TYPES, colour_type
    return width, height


def walk_chunks(data):
    """Walk every PNG chunk, verifying CRCs; return chunk types.

    A truncated or corrupted file fails here even if its
    header looked fine: each chunk's length must stay
    inside the file, each CRC must match, the stream
    must contain image data, and it must end with IEND
    exactly at the final byte.
    """
    types = []
    pos = 8
    while pos < len(data):
        assert pos + 12 <= len(data), "chunk header overruns file"
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        end = pos + 8 + length
        assert end + 4 <= len(data), "chunk body overruns file"
        crc_stored = struct.unpack(">I", data[end:end + 4])[0]
        crc_actual = zlib.crc32(data[pos + 4:end]) & 0xFFFFFFFF
        assert crc_actual == crc_stored, (ctype, crc_actual, crc_stored)
        types.append(ctype)
        pos = end + 4
        if ctype == CHUNK_IEND:
            break
    assert types and types[0] == CHUNK_IHDR, types[:1]
    assert CHUNK_IDAT in types, "no image data chunk"
    assert types[-1] == CHUNK_IEND, types[-1:]
    assert pos == len(data), (pos, len(data))
    return types


def validate_png_bytes(data):
    """Prove *data* is a whole PNG at the gate's exact size."""
    assert 0 < len(data) <= MAX_BYTES, len(data)
    width, height = parse_png_header(data)
    assert (width, height) == (EXPECTED_WIDTH, EXPECTED_HEIGHT), (width, height)
    types = walk_chunks(data)
    # Second-pass hardening (added after the first full
    # local run): v3 ships as a palette PNG because the
    # true-colour encode broke the size ceiling -- lock
    # the palette colour type and the PLTE chunk so a
    # swapped oversize file fails here, not at the gate.
    assert data[25] == 3, data[25]
    assert CHUNK_PLTE in types, types
    return data


def source_path():
    """Locate the stored entry.png beside this program."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(here, ENTRY_NAME)
    assert os.path.isfile(candidate), candidate
    return candidate


def output_path():
    """The scorer's /output when present, else ./output."""
    if os.path.isdir("/output"):
        return SYSTEM_OUTPUT_PATH
    os.makedirs("output", exist_ok=True)
    return os.path.join("output", ENTRY_NAME)


def _chmod_quietly(path, mode):
    """Apply *mode* if permitted; never mask a content error."""
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def write_atomically(destination, data):
    """Write *data* via a temp sibling, fix modes, then rename."""
    directory = os.path.dirname(destination)
    os.makedirs(directory, exist_ok=True)
    staging = destination + TMP_SUFFIX
    with open(staging, "wb") as handle:
        handle.write(data)
    _chmod_quietly(staging, FILE_MODE)
    os.replace(staging, destination)
    _chmod_quietly(destination, FILE_MODE)
    return destination


def main():
    with open(source_path(), "rb") as handle:
        picture = handle.read()
    validate_png_bytes(picture)
    landed_path = write_atomically(output_path(), picture)
    with open(landed_path, "rb") as handle:
        landed = handle.read()
    assert landed == picture, "landed bytes differ from source"
    validate_png_bytes(landed)
    print(f"wrote {landed_path} ({len(landed)} bytes, "
          f"{EXPECTED_WIDTH}x{EXPECTED_HEIGHT})")


if __name__ == "__main__":
    main()
