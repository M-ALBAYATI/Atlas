"""CodeMap: offline code graph per domain (medical: CM, E-Nabız, MM, CM Admin; JS/Razor/Angular -> web -> API -> Utility -> DAL -> Oracle).

Usage: python -I codemap.py [--domain NAME] <command> ...   (python -I codemap.py --help; README.md explains every command)
--domain picks domains/NAME (default: CODEMAP_DOMAIN, else medical). The code lives in core/ and domains/; this script only starts the command line.
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # -I leaves the script's folder off sys.path

if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--domain'] and len(args) > 1:     # before core is imported: core.config reads the domain once
        os.environ['CODEMAP_DOMAIN'] = args[1]; args = args[2:]
    elif args[:1] and args[0].startswith('--domain='):
        os.environ['CODEMAP_DOMAIN'] = args[0].split('=', 1)[1]; args = args[1:]
    from core.cli import main
    sys.exit(main(args))
