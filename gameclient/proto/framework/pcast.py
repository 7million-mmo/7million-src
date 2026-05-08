# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\pcast.pyo
# Compiled at: 2009-12-01 03:22:54
import logging, io, tokenize
from panda3d.core import Vec2, Vec3, Vec4, Point2, Point3, Point4

def __castScalar(token, name, src, scalarTypes):
    if token[1].lower() == name:
        token = next(src)
        if token[1] == '(':
            out = []
            token = next(src)
            while token[1] != ')':
                out.append(__castNumber(token, src))
                token = next(src)
                if token[1] == ',':
                    token = next(src)

            if len(out) in scalarTypes:
                return scalarTypes[len(out)](*out)
            else:
                raise ValueError('malformed scalar type (wrong number of elements)')
        else:
            raise SyntaxError('malformed expression %s' % str(token))
    return


def __castVec(token, src):
    return __castScalar(token, 'vec', src, {2: Vec2, 3: Vec3, 4: Vec4})


def __castPoint(token, src):
    return __castScalar(token, 'point', src, {2: Point2, 3: Point3, 4: Point4})


def __castDict(token, src):
    if token[1] == '{':
        out = {}
        token = next(src)
        while token[1] != '}':
            key = __cast(token, src)
            token = next(src)
            if token[1] != ':':
                raise SyntaxError('malformed dictionary')
            value = __cast(next(src), src)
            out[key] = value
            token = next(src)
            if token[1] == ',':
                token = next(src)

        return out
    return


def __castSequence(token, src, startToken, endToken, seperator):
    if token[1] == startToken:
        out = []
        token = next(src)
        while token[1] != endToken:
            out.append(__cast(token, src))
            token = next(src)
            if token[1] == endToken:
                continue
            if token[1] != seperator:
                raise SyntaxError('malformed sequence')
            token = next(src)

        return out
    return


def __castList(token, src):
    return __castSequence(token, src, '[', ']', ',')


def __castTuple(token, src):
    out = __castSequence(token, src, '(', ')', ',')
    if out is not None:
        out = tuple(out)
    return out


def __castString(token, src):
    if token[0] == tokenize.STRING:
        # Py3: tokens are already str; decode escape sequences without bytes.
        s = token[1][1:-1]
        try:
            return s.encode('latin-1', errors='backslashreplace').decode('unicode_escape')
        except Exception:
            return s
    return


def __castName(token, src):
    nameToCasterMapping = {'vec': __castVec, 'point': __castPoint, 
       'false': (lambda token, src: False), 
       'true': (lambda token, src: True), 
       'none': (lambda token, src: None)}
    if token[0] == tokenize.NAME:
        name = token[1]
        if name.lower() in nameToCasterMapping:
            return nameToCasterMapping[name.lower()](token, src)
        else:
            return name
    return


def __castNumber(token, src):
    sign = 1
    if token[0] == tokenize.OP and token[1] == '+':
        sign = 1
        token = next(src)
    elif token[0] == tokenize.OP and token[1] == '-':
        sign = -1
        token = next(src)
    if token[0] == tokenize.NUMBER:
        raw = token[1]
        try:
            return sign * int(raw, 0)
        except ValueError:
            # Py3: leading-zero decimals like '02' are invalid with base 0.
            # Strip the leading zeros and retry as plain decimal.
            stripped = raw.lstrip('0') or '0'
            if stripped != raw:
                try:
                    return sign * int(stripped)
                except ValueError:
                    pass
            return sign * float(raw)

    return


def __cast(token, src):
    out = __castDict(token, src)
    if out is not None:
        return out
    out = __castList(token, src)
    if out is not None:
        return out
    out = __castTuple(token, src)
    if out is not None:
        return out
    out = __castString(token, src)
    if out is not None:
        return out
    out = __castNumber(token, src)
    if out is not None:
        return out
    out = __castName(token, src)
    return out


def cast(txt):
    if type(txt) in [str, unicode]:
        txt = txt.strip()
        if txt:
            try:
                src = io.StringIO(txt).readline
                # Py3 tokenize emits ENCODING/NL/NEWLINE/INDENT/DEDENT/COMMENT
                # tokens that the original Py2-era parser doesn't understand.
                # Filter them out before handing the stream to __cast.
                _SKIP = {tokenize.NEWLINE, tokenize.NL, tokenize.INDENT,
                         tokenize.DEDENT, tokenize.COMMENT,
                         getattr(tokenize, 'ENCODING', -1)}
                # Merge adjacent NUMBER tokens where the first is '0' and the
                # second starts immediately after (Py3 splits '02' → '0','2').
                def _merge_leading_zeros(tokens):
                    prev = None
                    for t in tokens:
                        if t[0] in _SKIP:
                            continue
                        if (prev is not None and
                                prev[0] == tokenize.NUMBER and prev[1] == '0' and
                                t[0] == tokenize.NUMBER and
                                t[2][1] == prev[3][1]):  # adjacent columns
                            merged = tokenize.TokenInfo(
                                tokenize.NUMBER, prev[1] + t[1],
                                prev[2], t[3], prev[4])
                            prev = merged
                        else:
                            if prev is not None:
                                yield prev
                            prev = t
                    if prev is not None:
                        yield prev
                src = _merge_leading_zeros(tokenize.generate_tokens(src))
                out = __cast(next(src), src)
                for token in src:
                    if token[0] != tokenize.ENDMARKER:
                        raise SyntaxError('malformed expression %s' % str(token))

                return out
            except ValueError as msg:
                logging.error('Value Error (pcast): %s', msg)
            except SyntaxError as msg:
                logging.error('Syntax Error (pcast): %s', msg)
            except StopIteration:
                raise SyntaxError('malformed expression')
            except tokenize.TokenError as msg:
                logging.error('Syntax Error (pcast): %s', msg)

    return


def seralize(data):
    replaceMapping = {'Vec2': 'Vec', 
       'Vec3': 'Vec', 
       'Vec4': 'Vec', 
       'Point2': 'Point', 
       'Point3': 'Point', 
       'Point4': 'Point'}
    txt = str(data)
    for (key, value) in list(replaceMapping.items()):
        txt = txt.replace(key, value)

    return txt


# return  # was bare module-level return
