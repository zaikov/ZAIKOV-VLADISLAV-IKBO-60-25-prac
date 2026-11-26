"""Read a configuration from stdin and write XML to a file."""

import argparse
import sys
from decimal import DecimalException
from xml.etree import ElementTree as xml

from pyparsing import ParseBaseException

from translator import translate


def main():
    """Run the command-line translator and return its exit status."""
    parser = argparse.ArgumentParser(
        description="Преобразовать учебную конфигурацию в XML."
    )
    parser.add_argument("-o", "--output", required=True, help="Путь к XML")
    args = parser.parse_args()

    try:
        source = sys.stdin.buffer.read().decode("utf-8")
        tree = translate(source)
        xml.indent(tree)
        data = xml.tostring(tree.getroot(), "utf-8", xml_declaration=True)
        xml.fromstring(data)
        with open(args.output, "wb") as output:
            output.write(data)
    except ParseBaseException as error:
        print(
            f"Синтаксическая ошибка, строка {error.lineno}, "
            f"столбец {error.col}: {error.msg}\n{error.mark_input_line()}",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError, DecimalException, xml.ParseError) as error:
        message = str(error)
        if isinstance(error, DecimalException):
            message = "Число выходит за пределы допустимого диапазона"
        print(f"Ошибка: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
