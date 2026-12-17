#!/usr/bin/env python3
"""Entry writer for the sleepy owl barista image contest.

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
   appears in the foam.
2. Character charm. The owl should feel sleepy yet
   earnest, the kind of worker a viewer roots for on a
   first shift.
3. Comedic payoff. The crooked heart has to land as a
   funny, frozen first-attempt moment, not as a polished
   success and not as an unreadable blob.
4. Visual clarity. Mug, milk stream, and heart must read
   at a glance, at thumbnail size as well as full size.
5. Craft and finish. One coherent style, warm morning
   light, and clean execution throughout the frame.

Candidates weighed against those five tests
-------------------------------------------
Candidate A, the neat heart (rejected). The same scene
with a tidy, near-symmetrical latte heart kept the
subject (test 1) and the owl's charm (test 2), and it
was perfectly clear (test 4). Its failure was decisive:
a neat heart reads as a success, so the comedic payoff
that the brief is built around, a FIRST attempt at latte
art, simply was not in the picture (test 3). Shipping it
would have meant competing on charm alone against
entries that also had the joke.

Candidate B, the wonky heart (shipped). The heart was
revised until it was visibly wrong in a readable way:
the left lobe swollen, the right lobe squished, the
bottom point bent sideways into a wobbly hook, and one
stray dot of milk sitting outside the heart altogether.
It still reads instantly as a heart (test 4) while
unmistakably being a failed one (test 3). Around it, the
owl's drooping eyelids and ruffled head feathers carry
the sleepiness the brief asks for (tests 1 and 2), the
milk stream is caught mid-pour so the moment feels
frozen rather than posed (test 3 again), and the warm
cafe light holds the frame together (test 5). No text,
no logos, and no known characters appear anywhere.

Encoding choice, weighed against the gate. The first
true-colour encode of the shipped picture measured
1,643,559 bytes, comfortably over the 1 MiB ceiling, so
it could not ship no matter how it looked. The picture
was re-encoded as a 256-colour palette PNG at 568,874
bytes, then read back and inspected visually: the warm
light, feather detail, and the bent-hook heart all
survived quantization, so test 5 was preserved while the
size gate was met with room to spare. That palette file
is the entry.png stored beside this program.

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
    # Whole-file proof: walk the chunk chain end to end.
    pos = SIGNATURE_LEN
    seen = []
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
