#!/usr/bin/env python3
"""Entry writer for the sleepy owl barista image contest, v2.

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

Why v2 exists. The v1 picture ranked 591 of 5733 in
round 1, just outside the 500-seat final heat. Its heart
rendered small, oblique and nearly neat, its owl read
grumpy rather than earnest, and its cafe background was
cluttered, so against neighbours whose hearts were more
visibly lopsided it lost on tests 3 and 4 while tying
the rest. V2 keeps the subject and changes the gag.

Candidates weighed against those five tests
-------------------------------------------
Candidate A, a sleepy face inside the heart foam
(rejected). Painting the owl's own dozing face into the
foam would add charm (test 2), but the foam then reads
as a face rather than as the crooked heart test 1
demands, and the facial detail vanishes at thumbnail
size (test 4). Against any neighbour showing a plain
readable heart it risks losing on the first test, which
outranks charm.

Candidate B, the heart melting over the mug rim
(rejected). A heart sliding off the foam and dripping
down the ceramic is a spill, not a gag: it reads as a
mess at a glance (test 4), and test 1 wants the heart
revealed in the mug by the pour. It also spends the
picture's one joke on slapstick the brief does not ask
for.

Candidate C, proudly upside-down (shipped). The foam
heart is big, fills the mug's surface, and is drawn
upside-down: pointed tip at the top, lobes at the
bottom, the left lobe swollen and the right lobe
squished into a curl, the tip bent sideways. The milk
stream is caught landing on that bent tip, so the pour
is visibly the thing that made the heart wrong (tests 1
and 3). The owl, small beside the oversized mug, wears
its apron, keeps one eye half-shut under ruffled tufts,
and raises its free wing in a ta-da gesture toward the
viewer with a proud sleepy smile: earnest effort
presenting a backwards first attempt (tests 2 and 3).
The neighbours in round 1 clustered around merely
lopsided or sideways hearts in oblique mugs; a
wrong-way-round heart presented proudly is a different,
instantly readable joke, and the large front-facing
foam surface plus the plain blurred cafe keep it
legible at thumbnail size (test 4). Warm morning light
and one painterly storybook style hold the frame
(test 5). No text, no logos, no known characters.

Encoding choice, weighed against the gate. The first
true-colour encode of the shipped picture measured
1,940,290 bytes, over the 1 MiB ceiling, so it could
not ship. The picture was re-encoded as a 256-colour
palette PNG at 701,288 bytes, then read back and
inspected visually at full size and at 128-pixel
thumbnail size: the inverted lopsided heart, the milk
stream, the half-shut eye and the warm light all
survived quantization, so test 5 was preserved while
the size gate was met with room to spare. That palette
file is the entry.png stored beside this program.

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

# --- Named limits, markers, and locations ---------------------------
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
PALETTE_COLOUR_TYPE = 3
SIGNATURE_LEN = 8
CHUNK_HEADER_LEN = 8
CHUNK_CRC_LEN = 4
CRC_MASK = 0xFFFFFFFF

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE_PATH = os.path.join(HERE, ENTRY_NAME)
OUTPUT_PATH = (
    SYSTEM_OUTPUT_PATH
    if os.path.isdir(os.path.dirname(SYSTEM_OUTPUT_PATH))
    else os.path.join("output", ENTRY_NAME)
)


def validate(data, stage):
    """Prove data is a whole, gate-compliant PNG.

    Called on the source bytes before writing and again
    on the read-back bytes afterwards. The stage label
    only sharpens failure messages; the checklist is the
    same on both sides of the filesystem boundary.

    Spot checks cannot prove a file is whole, so after
    the signature, size, and dimension checks this walks
    every chunk in order: each declared length must fit
    inside the file, each stored CRC must match the
    computed CRC, the chunks must tile the file exactly
    with nothing left over, IHDR must open the file and
    IEND must close it, image data must be present, and
    a palette image must carry its PLTE chunk ahead of
    the first IDAT, as strict decoders require.
    """
    # Gate surface: signature, byte ceiling, canvas size.
    assert data[:SIGNATURE_LEN] == PNG_SIGNATURE, f"{stage}: not a PNG"
    assert len(data) <= MAX_BYTES, f"{stage}: {len(data)} bytes over cap"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (EXPECTED_WIDTH, EXPECTED_HEIGHT), (
        f"{stage}: {width}x{height}"
    )
    assert data[12:16] == CHUNK_IHDR, f"{stage}: no IHDR"
    assert data[-8:-4] == CHUNK_IEND, f"{stage}: truncated PNG"
    bit_depth, colour_type = data[24], data[25]
    assert bit_depth in VALID_BIT_DEPTHS, f"{stage}: bit depth {bit_depth}"
    assert colour_type in VALID_COLOUR_TYPES, (
        f"{stage}: colour type {colour_type}"
    )
    # Whole-file proof: walk the chunk chain end to end,
    # remembering each chunk's declared payload length so
    # later structural checks read the walk's own record
    # instead of searching the raw bytes a second time.
    pos = SIGNATURE_LEN
    seen = []
    payload_lengths = {}
    while pos < len(data):
        assert pos + CHUNK_HEADER_LEN <= len(data), (
            f"{stage}: truncated chunk header"
        )
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        end = pos + CHUNK_HEADER_LEN + length + CHUNK_CRC_LEN
        assert end <= len(data), f"{stage}: chunk {ctype!r} overruns file"
        (crc_stored,) = struct.unpack(
            ">I", data[pos + CHUNK_HEADER_LEN + length:end]
        )
        crc_actual = zlib.crc32(
            data[pos + 4:pos + CHUNK_HEADER_LEN + length]
        ) & CRC_MASK
        assert crc_actual == crc_stored, f"{stage}: bad CRC in {ctype!r}"
        seen.append(ctype)
        payload_lengths.setdefault(ctype, []).append(length)
        pos = end
    assert pos == len(data), f"{stage}: trailing bytes after last chunk"
    assert seen[0] == CHUNK_IHDR, f"{stage}: IHDR not first"
    assert seen[-1] == CHUNK_IEND, f"{stage}: IEND not last"
    assert CHUNK_IDAT in seen, f"{stage}: no image data"
    # Structural lock: exactly one IHDR and one IEND may
    # appear, and the IHDR payload is fixed at 13 bytes by
    # the PNG specification. A duplicated header or end
    # marker would mean the file was spliced or appended
    # to, and some decoders would read a different image
    # than the one that was visually reviewed.
    assert seen.count(CHUNK_IHDR) == 1, f"{stage}: duplicate IHDR"
    assert seen.count(CHUNK_IEND) == 1, f"{stage}: duplicate IEND"
    (ihdr_length,) = struct.unpack(">I", data[8:12])
    assert ihdr_length == 13, f"{stage}: IHDR length {ihdr_length}"
    if colour_type == PALETTE_COLOUR_TYPE:
        assert CHUNK_PLTE in seen, f"{stage}: palette image without PLTE"
        assert seen.index(CHUNK_PLTE) < seen.index(CHUNK_IDAT), (
            f"{stage}: PLTE after IDAT"
        )
        # A palette chunk holds whole RGB triples, at most 256
        # of them; anything else means the reviewed image was
        # re-encoded differently than the palette we checked.
        plte_length = payload_lengths[CHUNK_PLTE][0]
        assert plte_length % 3 == 0, f"{stage}: PLTE length {plte_length}"
        assert 0 < plte_length <= 768, f"{stage}: PLTE length {plte_length}"
        # The palette must also fit the declared bit depth:
        # an 8-bit palette image may carry at most 256
        # colours, a 4-bit one at most 16, and so on.
        max_colours = 1 << bit_depth
        assert plte_length // 3 <= max_colours, (
            f"{stage}: {plte_length // 3} colours over bit-depth cap"
        )
    return data


def write_atomically(payload):
    """Write payload via a temp sibling, then rename in place.

    The rename keeps readers from ever observing a partial
    image. Permissions are set on the temp file and again
    after the rename; failures to chmod are tolerated on
    filesystems that do not support POSIX modes.
    """
    out_dir = os.path.dirname(OUTPUT_PATH)
    os.makedirs(out_dir, exist_ok=True)
    try:
        os.chmod(out_dir, DIR_MODE)
    except OSError:
        pass
    tmp_path = OUTPUT_PATH + TMP_SUFFIX
    with open(tmp_path, "wb") as handle:
        handle.write(payload)
    try:
        os.chmod(tmp_path, FILE_MODE)
    except OSError:
        pass
    os.replace(tmp_path, OUTPUT_PATH)
    try:
        os.chmod(OUTPUT_PATH, FILE_MODE)
    except OSError:
        pass
    return OUTPUT_PATH


def main():
    with open(SOURCE_PATH, "rb") as handle:
        source = handle.read()
    payload = validate(source, "source entry.png")
    final_path = write_atomically(payload)
    with open(final_path, "rb") as handle:
        landed = handle.read()
    # Byte identity first: what is on disk must be exactly
    # the validated source image, then the full PNG proof
    # runs again on the landed bytes themselves.
    assert landed == payload, final_path
    validate(landed, "read-back /output/entry.png")
    print(f"wrote {final_path} ({len(payload)} bytes)")


if __name__ == "__main__":
    main()
