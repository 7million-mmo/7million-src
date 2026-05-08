from functools import reduce
# uncompyle6 version 3.9.3
# Python bytecode version base 2.5 (62131)
# Decompiled from: Python 3.9.6 (default, Jan  9 2026, 11:03:41) 
# [Clang 17.0.0 (clang-1700.6.4.2)]
# Embedded file name: client\libs\minigames\core\utilities.pyo
# Compiled at: 2009-12-01 03:22:38


def unpack(packedValues, useLastElement=True):
    # Each packed byte holds two 4-bit stone types: low nibble = first
    # stone, high nibble = second. The decompiled body
    #     ret = reduce(list.__add__, [x for x in packedValues])
    # is broken (ints have no list __add__); restore the original intent.
    ret = []
    for x in packedValues:
        ret.append(x & 0x0F)
        ret.append((x >> 4) & 0x0F)
    if not useLastElement and ret:
        del ret[-1]
    return ret


def pack(unpackedValues):
    # Pair up consecutive stones into nibble-packed bytes, padding the tail
    # with 0 if the count is odd. The decompile produced
    #     return [x for (x, y) in zip(uv[0:l:2], uv[1:l:2])]
    # which silently drops every second value; restore the pair encoding.
    uv = list(unpackedValues)
    if len(uv) % 2 == 1:
        uv.append(0)
    return [(a & 0x0F) | ((b & 0x0F) << 4)
            for a, b in zip(uv[0::2], uv[1::2])]


# return  # was bare module-level return
