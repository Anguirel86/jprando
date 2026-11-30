import argparse
import io
import tempfile
import unittest
from pathlib import Path

from jprando.options.options import (
    JPFlags,
    get_arg_parser,
    parse_settings_file,
    parse_settings_file_data,
    to_flag_data,
)


class TestGetArgParser(unittest.TestCase):

    def setUp(self):
        self.parser = get_arg_parser()

    def test_parser_accepts_integer_argument(self):
        args = self.parser.parse_args(["--eggs-required", "5"])

        self.assertEqual(int(args.eggs_required), 5)

    def test_parser_accepts_boolean_arguments(self):
        args = self.parser.parse_args([
            "--entrance-rando",
            "--multiworld",
            "--infinite-ammo",
        ])

        self.assertTrue(args.entrance_rando)
        self.assertTrue(args.multiworld)
        self.assertTrue(args.infinite_ammo)

    def test_boolean_arguments_default_to_none(self):
        args = self.parser.parse_args([])

        self.assertFalse(hasattr(args, "entrance_rando"))
        self.assertFalse(hasattr(args, "multiworld"))
        self.assertFalse(hasattr(args, "infinite_ammo"))

    def test_nested_dataclass_arguments_are_available(self):
        args = self.parser.parse_args([
            "--passive-health-regen",
            "--infinite-lives",
            "--warp-home",
        ])

        self.assertTrue(args.passive_health_regen)
        self.assertTrue(args.infinite_lives)
        self.assertTrue(args.warp_home)


class TestToFlagData(unittest.TestCase):

    def test_extracts_integer_argument(self):
        namespace = argparse.Namespace(eggs_required=7)

        flags = JPFlags()
        to_flag_data(namespace, flags)

        self.assertEqual(flags.eggs_required, 7)

    def test_extracts_boolean_arguments(self):
        namespace = argparse.Namespace(
            entrance_rando=True,
            multiworld=True,
        )

        flags = JPFlags()
        to_flag_data(namespace, flags)

        self.assertTrue(flags.entrance_rando)
        self.assertTrue(flags.multiworld)

    def test_extracts_nested_arguments(self):
        namespace = argparse.Namespace(
            passive_health_regen=True,
            infinite_ammo=True,
            warp_home=True,
        )

        flags = JPFlags()
        to_flag_data(namespace, flags)

        self.assertTrue(flags.qol_flags.passive_health_regen)
        self.assertTrue(flags.qol_flags.infinite_ammo)
        self.assertTrue(flags.qol_flags.warp_home)

    def test_missing_arguments_preserve_defaults(self):
        namespace = argparse.Namespace()

        flags = JPFlags()
        to_flag_data(namespace, flags)

        self.assertEqual(flags.eggs_required, 18)
        self.assertFalse(flags.entrance_rando)
        self.assertFalse(flags.qol_flags.infinite_ammo)

    def test_does_not_modify_unprovided_flags(self):
        flags = JPFlags(
            eggs_required=12,
            entrance_rando=True,
        )

        namespace = argparse.Namespace()
        to_flag_data(namespace, flags)

        self.assertEqual(flags.eggs_required, 12)
        self.assertTrue(flags.entrance_rando)


class TestParseSettingsFileData(unittest.TestCase):

    def test_parses_integer_setting(self):
        data = io.StringIO("""
eggs_required = 0
""")

        flags = JPFlags()
        parse_settings_file_data(data, flags)

        self.assertEqual(flags.eggs_required, 0)

    def test_parses_boolean_settings(self):
        data = io.StringIO("""
entrance_rando = true
multiworld = true
""")
        flags = JPFlags()
        parse_settings_file_data(data, flags)

        self.assertTrue(flags.entrance_rando)
        self.assertTrue(flags.multiworld)

    def test_parses_nested_settings(self):
        data = io.StringIO("""
passive_health_regen = true
infinite_lives = true
infinite_ammo = true
warp_home = true
""")

        flags = JPFlags()
        parse_settings_file_data(data, flags)

        self.assertTrue(flags.qol_flags.passive_health_regen)
        self.assertTrue(flags.qol_flags.infinite_lives)
        self.assertTrue(flags.qol_flags.infinite_ammo)
        self.assertTrue(flags.qol_flags.warp_home)

    def test_empty_settings_use_defaults(self):
        data = io.StringIO("")

        flags = JPFlags()
        parse_settings_file_data(data, flags)

        self.assertEqual(flags, JPFlags())

    def test_unprovided_settings_preserve_defaults(self):
        data = io.StringIO("""
eggs_required =10
""")

        flags = JPFlags()
        parse_settings_file_data(data, flags)

        self.assertEqual(flags.eggs_required, 10)
        self.assertFalse(flags.entrance_rando)
        self.assertFalse(flags.multiworld)
        self.assertFalse(flags.qol_flags.infinite_ammo)


class TestParseSettingsFile(unittest.TestCase):

    def test_reads_settings_from_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_path = Path(temp_dir) / "settings.toml"

            settings_path.write_text(
                "eggs_required = 10\nentrance_rando = true\n",
                encoding="utf-8",
            )

            flags = JPFlags()
            parse_settings_file(settings_path, flags)

            self.assertEqual(flags.eggs_required, 10)
            self.assertTrue(flags.entrance_rando)

    def test_missing_file_raises_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            settings_path = Path(temp_dir) / "missing.toml"

            flags = JPFlags()
            with self.assertRaises(FileNotFoundError):
                parse_settings_file(settings_path, flags)


class TestOptionPrecedence(unittest.TestCase):

    def setUp(self):
        self.parser = get_arg_parser()

    def test_cli_overrides_file(self):
        data = io.StringIO("""
eggs_required = 10
infinite_ammo = false
entrance_rando = true
""")

        with tempfile.TemporaryDirectory() as temp_dir:
            settings_path = Path(temp_dir) / "settings.toml"

            settings_path.write_text(data.getvalue(), encoding="utf-8")

            args = self.parser.parse_args([
                "--settings-file", f"{settings_path}",
                "--eggs-required", "5",
                "--infinite-ammo",
            ])

            flags = JPFlags()
            to_flag_data(args, flags)

            self.assertEqual(flags.eggs_required, 5)
            self.assertTrue(flags.qol_flags.infinite_ammo)
            self.assertTrue(flags.entrance_rando)


if __name__ == "__main__":
    unittest.main()
