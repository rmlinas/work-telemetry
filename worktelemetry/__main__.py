"""Entry point for python -m worktelemetry."""
import sys
from . import observe, telemetry, summary
def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("usage: python -m worktelemetry {observe,export,summary} ...")
        return 0
    command = sys.argv.pop(1)
    if command == "observe": return observe.main()
    if command == "export": return telemetry.main()
    if command == "summary": return summary.main()
    print("unknown subcommand", file=sys.stderr)
    return 2
if __name__ == "__main__": sys.exit(main())
