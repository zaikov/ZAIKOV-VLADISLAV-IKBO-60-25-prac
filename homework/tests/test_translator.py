"""Test the configuration grammar, evaluation, and command-line tool."""

import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as xml

from pyparsing import ParseBaseException

from translator import TranslationError, translate


HOMEWORK = Path(__file__).resolve().parents[1]


class TranslatorTests(unittest.TestCase):
    """Cover literals, nesting, constant operations, and diagnostics."""

    def test_values_and_comments(self):
        """Preserve order, nesting, text, and empty arrays."""
        source = (
            '--[[first line\nsecond line]]\n'
            'array(12., @"\t<&> --[[text]]", array(0.25, array()))'
        )
        root = translate(source).getroot()
        self.assertEqual(root.findtext("array/number"), "12")
        self.assertEqual(root.findtext("array/string"), "\t<&> --[[text]]")
        self.assertEqual(root.findtext("array/array/number"), "0.25")
        self.assertEqual(len(root.find("array/array/array")), 0)

    def test_constants_and_arithmetic(self):
        """Evaluate all binary operations and resolve earlier declarations."""
        source = (
            "x_1 <- 5.; y <- $+ x_1 1$;\n"
            "array($- y 2$, $* 2 $+ 1 2$$, $/ x_1 2$)"
        )
        root = translate(source).getroot()
        self.assertEqual(root.findtext("constant[@name='y']/number"), "6")
        numbers = [item.text for item in root.findall("array/number")]
        self.assertEqual(numbers, ["4", "6", "2.5"])

    def test_length_and_references(self):
        """Count array items and Unicode characters inside expressions."""
        source = 'items <- array(array(), @"абв"); array($len(items)$, '
        source += '$+ $len @"абв"$ $len(array())$$, $items$)'
        root = translate(source).getroot()
        numbers = [item.text for item in root.findall("array/number")]
        self.assertEqual(numbers, ["2", "3"])
        self.assertEqual(root.findtext("array/array/string"), "абв")

    def test_malformed_input(self):
        """Reject incomplete constructs and values outside the grammar."""
        examples = (
            "2", "array(1.,)", '@"unfinished', "--[[unfinished",
            "x <- 1.", "bad-name <- 1.;", "Upper <- 4.;",
            "$+ 1$", "$/ 2 1", "array(1. 2.)",
        )
        for source in examples:
            with self.subTest(source=source):
                with self.assertRaises(ParseBaseException):
                    translate(source)

    def test_invalid_constant_expressions(self):
        """Reject unknown names, duplicate names, and invalid operands."""
        examples = (
            "$unknown$", "x <- 1.; x <- 2.;", "$/ 2 0$",
            '$+ @"x" 2$', "$len(5.)$",
        )
        for source in examples:
            with self.subTest(source=source):
                with self.assertRaises(TranslationError):
                    translate(source)

    def test_examples_through_cli(self):
        """Produce valid XML files from the three example configurations."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "config.xml"
            for example in sorted((HOMEWORK / "examples").glob("*.cfg")):
                with self.subTest(example=example.name):
                    result = subprocess.run(
                        [HOMEWORK / "run.sh", "-o", output],
                        input=example.read_text(encoding="utf-8"),
                        text=True,
                        capture_output=True,
                        check=True,
                    )
                    self.assertEqual(result.stdout, "")
                    root = xml.parse(output).getroot()
                    self.assertEqual(root.tag, "config")
                    self.assertIsNotNone(root.find("array"))

    def test_cli_syntax_error(self):
        """Report the error on stderr and leave the output file intact."""
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "config.xml"
            output.write_text("<previous/>", encoding="utf-8")
            result = subprocess.run(
                [HOMEWORK / "run.sh", "--output", output],
                input="array(1.,)",
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("строка", result.stderr)
            self.assertIn("столбец", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "<previous/>")
