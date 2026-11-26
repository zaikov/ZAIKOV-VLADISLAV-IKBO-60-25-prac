"""Translate the variant 12 configuration language to XML."""

from decimal import Decimal
from operator import add, mul, sub, truediv
from xml.etree import ElementTree as xml

import pyparsing as pp


NAME_CHARACTERS = pp.alphanums + "_"
OPERATIONS = {"+": add, "-": sub, "*": mul, "/": truediv}


def deferred(method):
    """Build an expression that can be evaluated in source order."""

    def build(tokens):
        arguments = tuple(tokens)

        def evaluate(context):
            return method(context, *arguments)

        return evaluate

    return build


def make_parser():
    """Define the grammar using pyparsing parser combinators."""
    value = pp.Forward()
    operand = pp.Forward()
    name = pp.Regex(r"[a-z][a-z0-9_]*")
    number = pp.Regex(r"\d+\.\d*").set_parse_action(
        deferred(Evaluate.number)
    )
    integer = pp.Regex(r"\d+").set_parse_action(deferred(Evaluate.number))
    string = pp.Regex(r'@"[^"]*"').set_parse_action(
        deferred(Evaluate.string)
    )
    left, right, dollar = map(pp.Suppress, "()$")
    array = (
        pp.Keyword("array", NAME_CHARACTERS).suppress() + left
        - pp.Optional(pp.DelimitedList(value)) - right
    ).set_parse_action(deferred(Evaluate.array))
    reference = name.copy().set_parse_action(deferred(Evaluate.reference))
    arithmetic = (pp.one_of(OPERATIONS) + operand + operand).set_parse_action(
        deferred(Evaluate.arithmetic)
    )
    length = (
        pp.Keyword("len", NAME_CHARACTERS).suppress()
        + (left - operand - right | operand)
    ).set_parse_action(deferred(Evaluate.length))
    value <<= number | string | array | (
        dollar - (arithmetic | length | operand) - dollar
    )
    operand <<= value | integer | reference
    declaration = (
        name + pp.Suppress("<-") - value - pp.Suppress(";")
    ).set_parse_action(deferred(Evaluate.declaration))
    document = pp.ZeroOrMore(declaration | value)
    comment = pp.Regex(r"--\[\[(?s:.*?)\]\]")
    return document.parse_with_tabs().ignore(comment)


class TranslationError(ValueError):
    """Report an invalid constant declaration or expression."""


class Evaluate:
    """Evaluate declarations and expressions in source order."""

    def __init__(self):
        """Start with an empty namespace for this document."""
        self.constants = {}

    def declaration(self, name, value):
        """Register a constant after evaluating its value."""
        value = value(self)
        if name in self.constants:
            raise TranslationError(f"Константа {name!s} уже объявлена")
        self.constants[name] = value
        return name, value

    def reference(self, name):
        """Resolve an already declared constant."""
        if name not in self.constants:
            raise TranslationError(f"Неизвестная константа {name!s}")
        return self.constants[name]

    def number(self, token):
        """Convert a numeric literal to a decimal value."""
        return Decimal(token)

    def string(self, token):
        """Remove the string delimiters."""
        return token[2:-1]

    def array(self, *values):
        """Collect array items in order."""
        return [value(self) for value in values]

    def arithmetic(self, operator, left, right):
        """Apply a binary arithmetic operator to two numbers."""
        left, right = left(self), right(self)
        if not isinstance(left, Decimal) or not isinstance(right, Decimal):
            raise TranslationError(f"Операция {operator} требует два числа")
        if operator == "/" and not right:
            raise TranslationError("Деление на ноль")
        return OPERATIONS[operator](left, right)

    def length(self, value):
        """Return the number of array items or string characters."""
        value = value(self)
        if not isinstance(value, (list, str)):
            raise TranslationError("len требует массив или строку")
        return Decimal(len(value))


PARSER = make_parser()


def append_value(parent, value):
    """Append one typed value to an XML element."""
    if isinstance(value, list):
        array = xml.SubElement(parent, "array")
        for item in value:
            append_value(array, item)
    elif isinstance(value, Decimal):
        xml.SubElement(parent, "number").text = format(value, "f")
    else:
        xml.SubElement(parent, "string").text = value


def translate(source):
    """Parse a complete document and return its XML tree."""
    expressions = PARSER.parse_string(source, parse_all=True)
    context = Evaluate()
    root = xml.Element("config")
    for expression in expressions:
        value = expression(context)
        if isinstance(value, tuple):
            name, constant = value
            element = xml.SubElement(root, "constant", name=str(name))
            append_value(element, constant)
        else:
            append_value(root, value)
    return xml.ElementTree(root)
