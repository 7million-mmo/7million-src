# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: proto\framework\casts\SequenceCast.pyo
# Compiled at: 2009-12-01 03:22:54
from proto.framework.cast import cast
from proto.framework.Caster import Caster

class SequenceCast(Caster):

    def __init__(self, cls, left, right, seperator):
        self.cls = cls
        self.left = left
        self.right = right
        self.seperator = seperator
        return

    def accepted(self, value):
        return value and value[0] == self.left and value[-1] == self.right

    def split(self, value):
        words = []
        word = ''
        stack = []
        for (i, v) in enumerate(value):
            if v == self.left:
                stack.append(i)
                word += v
            elif v == self.right:
                stack.pop()
                word += v
            elif v == self.seperator and not stack:
                words.append(word.strip())
                word = ''
            else:
                word += v

        if word.strip():
            words.append(word.strip())
        return words

    def __call__(self, value):
        value = value[1:-1]
        values = self.split(value)
        if values:
            values = [cast(v) for v in values]
            return self.cls(values)
        else:
            return self.cls()
        return


# return  # was bare module-level return
