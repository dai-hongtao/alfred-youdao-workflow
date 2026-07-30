# -*- coding: utf-8 -*-
"""Action helper for the Youdao workflow (Python 2.7 and 3.x)."""
from __future__ import print_function

import os
import subprocess
import sys
import webbrowser


def main():
    parts = sys.argv[1].split('$%') if len(sys.argv) > 1 else []
    parts += [''] * (5 - len(parts))
    operation = sys.argv[2] if len(sys.argv) > 2 else ''
    if parts[4] == 'error':
        webbrowser.open('https://blog.naaln.com/2017/04/alfred-youdao-intro/')
        return
    if parts[4]:
        return
    if operation == 'search':
        sys.stdout.write(parts[0].strip())
    elif operation == 'copy':
        sys.stdout.write(parts[1].strip())
    elif operation == 'pronounce':
        if parts[2]:
            subprocess.call(['say', '--voice=Samantha', parts[2]])
        if parts[3]:
            subprocess.call(['say', '--voice=Ting-Ting', parts[3]])


if __name__ == '__main__':
    main()
