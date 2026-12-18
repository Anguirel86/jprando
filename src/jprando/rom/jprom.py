import hashlib
import io
import typing

from jprando.rom.freespace import FreeSpaceManager
from jprando.rom.symbolregistry import SymbolRegistry


class JPRomException(Exception):
    pass


@typing.final
class JPRom:
    """
    Manage the data for the Jurassic Park ROM image.

    The JPRom class is the primary interface for working with Jurassic Park ROM data.  It
    is responsible for loading/validating the ROM, handling ROM expansion, and managing
    free space and resource symbol registration.

    This class will only accept an unheadered vanilla Jurassic Park (USA) ROM, and
    correctly modifies/updates the SNES cartridge header when writing the modified
    ROM back to disk.

    Functions are provided to reserve space, write patch data, and ROM-to-CPU
    address conversion.
    """

    JPUSA_MD5_HASH: typing.Final[str] = "bb9c2f667ced16a2e605b385c041c744"

    # Expanded ROM size (3MB)
    _ROM_SIZE: int = 0x30_0000

    def __init__(self, rom: bytes | str):
        if isinstance(rom, str):
            with open(rom, "rb") as file:
                self._rom_buf = io.BytesIO(file.read())
        elif isinstance(rom, bytes):  # pyright: ignore[reportUnnecessaryIsInstance]
            self._rom_buf = io.BytesIO(rom)
        else:
            raise JPRomException("Invalid ROM source")  # pyright: ignore[reportUnreachable]

        rommd5 = hashlib.md5()
        rommd5.update(self._rom_buf.getbuffer())

        if rommd5.hexdigest() != self.JPUSA_MD5_HASH:
            raise JPRomException("Invalid hash. Please use a Jurassic Park USA ROM")

        self.free_space_manager = FreeSpaceManager()
        self.symbols = SymbolRegistry()
        self._expand_rom()

    def _expand_rom(self) -> None:
        """
        Expand the Jurassic Park ROM data to 3MB
        and update the SNES headers appropriately.
        """

        # Update ROM max size from 2MB to 4MB
        _ = self._rom_buf.seek(0x7FD7)
        _ = self._rom_buf.write(bytes([0x0C]))

        # Update with a temp checksum
        _ = self._rom_buf.seek(0x7FDC)
        _ = self._rom_buf.write(bytes([0x00, 0x00, 0xFF, 0xFF]))

        # Expand the ROM to 3MB
        # Could go to 4MB, but 1MB should be more than enough space
        _ = self._rom_buf.seek(0, io.SEEK_END)
        _ = self._rom_buf.write(b"\x00" * 0x10_0000)

        # Mark the newly created space as free space
        self._init_free_space()

    def _init_free_space(self) -> None:
        """
        Set the initial free space for the expanded ROM.
        """
        # The ROM was expanded from 2MB to 3MB, this leave 32 banks of 32k bytes
        # as newly minted free space.
        start = 0x20_0000
        bank_size = self.free_space_manager.MAX_BLOCK_SIZE
        for addr in range(start, self._ROM_SIZE, bank_size):
            self.free_space_manager.mark_free(addr, addr + bank_size - 1)

    @staticmethod
    def to_cpu_addr(rom_addr: int) -> int:
        """
        Convert a ROM address to a CPU address for branches/jumps

        Jurassic Park is a LoROM game, meaning it only uses 32k of each bank,
        specifically, the upper half (0x8000-0xFFFF)
        Program memory is mapped starting at 0x80_0000
        """
        if rom_addr < 0:
            raise JPRomException(f"Invalid address: {rom_addr}")

        # Divide by 32k to get the bank offset
        bank = 0x80 + (rom_addr >> 15)
        # shift remaining addr into upper half of the bank
        addr = 0x8000 + (rom_addr & 0x7FFF)

        # Combine the bank and address
        return (bank << 16) | addr

    @staticmethod
    def from_cpu_addr(cpu_addr: int) -> int:
        """
        Convert a CPU address to a ROM address for patch writes.
        """
        # Catch invalid addresses, before the first bank, or in the first half
        # of the bank (mapped to loRAM and IO registers in the SNES).
        if (cpu_addr) < 0x80_0000 or (cpu_addr & 0x8000) == 0:
            raise JPRomException(f"Invalid address: {cpu_addr}")

        # Isolate the bank offset
        bank = (cpu_addr >> 16) - 0x80
        # Shift the remaining address down from the upper half of the bank
        addr = cpu_addr & 0x7FFF

        return (bank * 0x8000) + addr

    def read(self, addr: int, size: int) -> bytes:
        """
        Read the requested number of bytes from the given address.
        """
        if addr < 0:
            raise JPRomException(f"Invalid start address. Cannot be less than zero: {addr}")

        end = addr + size - 1
        if end >= self._ROM_SIZE:
            raise JPRomException(f"Attempt to read beyond the ROM bounds: {end}")

        _ = self._rom_buf.seek(addr)
        return self._rom_buf.read(size)

    def write(self, addr: int, data: bytes) -> None:
        """
        Write the given data starting at the given address.
        """
        if addr < 0:
            raise JPRomException(f"Invalid start address. Cannot be less than zero: {addr}")

        end = addr + len(data) - 1
        if end >= self._ROM_SIZE:
            raise JPRomException(f"Attempt to write beyond the ROM bounds: {end}")

        _ = self._rom_buf.seek(addr)
        _ = self._rom_buf.write(data)

    def write_patch_with_padding(self, addr: int, end_addr: int, data: bytes) -> None:
        """
        Write to the ROM and pad out any extra bytes with NOP instructions.
        """
        total_bytes = end_addr - addr
        if total_bytes < len(data):
            raise JPRomException("Data overlaps end address")

        self.write(addr, data)
        pad_bytes = total_bytes - len(data)
        # TODO: This could be smarter for big gaps with a jump or branch
        #       instead of a long string of NOPs.
        nops = bytes(b"\xea" * pad_bytes)
        _ = self._rom_buf.seek(addr + len(data))
        _ = self._rom_buf.write(nops)

    def reserve(self, requested_size: int, addr: int | None = None, name: str | None = None) -> int:
        """
        Get the next free address to store data to the ROM.
        This is a ROM (file) address, not a CPU address.
        Requested_size is the size of the requested free space in bytes.
        The requested space will be reserved.

        If a name is provided, the reserved space will be listed in the
        ROM's symbol registry.

        NOTE: If a specific address is not supplied, the first available
              block with enough space will be chosen automatically.
        """
        reserved_addr = self.free_space_manager.reserve(requested_size, addr)
        if name is not None:
            self.symbols.register_symbol(name, reserved_addr, requested_size)

        return reserved_addr

    def get_buffer(self) -> memoryview[int]:
        """
        Return a read-only copy of the underlying memoryview of this ROM.
        """
        return self._rom_buf.getbuffer().toreadonly()

    def finalize(self) -> None:
        """
        Recalculate and write the ROM checksum to finalize this ROM.
        """
        # Reset the checksum to a known neutral value before calculating.
        # This was already done in the constructor, but do it again just incase
        # the user changed the checksum at some point.
        _ = self._rom_buf.seek(0x7FDC)
        _ = self._rom_buf.write(bytes([0x00, 0x00, 0xFF, 0xFF]))

        # NOTE: Count the new banks twice.
        #       Because the ROM was only expanded to 3MB instead of the full 4, the
        #       data in banks C0-DF get mirrored into E0-FF on real hardware. We don't
        #       need to actually mirror the data in the file, but the checksum does need
        #       to account for the mirroring.
        with self._rom_buf.getbuffer() as buffer:
            sum_first_2mb = sum(buffer[0:0x200000])
            sum_mirror_new_banks = 2 * sum(buffer[0x200000:])
            checksum = (sum_first_2mb + sum_mirror_new_banks) & 0xFFFF
            complement = checksum ^ 0xFFFF

        self.write(0x7FDE, checksum.to_bytes(2, byteorder="little", signed=False))
        self.write(0x7FDC, complement.to_bytes(2, byteorder="little", signed=False))

    def write_to_file(self, file_name: str) -> None:
        """
        Update the SNES header checksum and write the ROM to file
        """
        # Perform ROM finalization before writing the file.
        self.finalize()

        # Write file
        with open(file_name, "wb") as f:
            _ = f.write(self._rom_buf.getbuffer())
