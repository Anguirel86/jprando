import argparse
import io
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from jprando.options.options import (
    JPFlags,
    OptionsException,
    _extract_args,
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
        args = self.parser.parse_args(
            [
                "--entrance-rando",
                "--multiworld",
                "--infinite-ammo",
            ]
        )

        self.assertTrue(args.entrance_rando)
        self.assertTrue(args.multiworld)
        self.assertTrue(args.infinite_ammo)

    def test_boolean_arguments_default_to_none(self):
        args = self.parser.parse_args([])

        self.assertEqual(args.entrance_rando, None)
        self.assertEqual(args.multiworld, None)
        self.assertEqual(args.infinite_ammo, None)

    def test_nested_dataclass_arguments_are_available(self):
        args = self.parser.parse_args(
            [
                "--passive-health-regen",
                "--infinite-lives",
                "--warp-home",
            ]
        )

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

            args = self.parser.parse_args(
                [
                    "--settings-file",
                    f"{settings_path}",
                    "--eggs-required",
                    "5",
                    "--infinite-ammo",
                ]
            )

            flags = JPFlags()
            to_flag_data(args, flags)

            self.assertEqual(flags.eggs_required, 5)
            self.assertTrue(flags.qol_flags.infinite_ammo)
            self.assertTrue(flags.entrance_rando)


class TestExtractArgsValidation(unittest.TestCase):
    """Tests for type checking, enum parsing, and validation in _extract_args."""

    def test_rejects_bool_for_integer_field(self):
        # bool is a subclass of int in Python; verify it is rejected for int fields
        data = io.StringIO("eggs_required = true\n")
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_string_for_integer_field(self):
        data = io.StringIO('eggs_required = "10"\n')
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_integer_for_boolean_field(self):
        data = io.StringIO("entrance_rando = 1\n")
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_string_for_boolean_field(self):
        data = io.StringIO('entrance_rando = "true"\n')
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_invalid_nested_boolean_field(self):
        data = io.StringIO('infinite_ammo = "yes"\n')
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_unknown_option_in_settings(self):
        data = io.StringIO("not_a_real_option = true\n")
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_runs_dataclass_validation_on_out_of_range_eggs(self):
        data = io.StringIO("eggs_required = 99\n")
        flags = JPFlags()

        with self.assertRaises(OptionsException):
            parse_settings_file_data(data, flags)

    def test_rejects_unsupported_field_type(self):
        @dataclass
        class UnsupportedFlags:
            unsupported_field: float = 1.5

            group_title: ClassVar[str] = "Unsupported Flags"

            def validate(self) -> bool:
                return True

        flags = UnsupportedFlags()
        with self.assertRaises(OptionsException):
            _extract_args(flags, {"unsupported_field": 2.5})


if __name__ == "__main__":
    unittest.main()
