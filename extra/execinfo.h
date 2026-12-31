// JUCE prints a backtrace where it can; musl has none, so this is an empty
// one for it to compile with
#pragma once

static inline int backtrace(void **buffer, int size)
{
    (void) buffer;
    (void) size;
    return 0;
}

static inline char **backtrace_symbols(void *const *buffer, int size)
{
    (void) buffer;
    (void) size;
    return 0;
}
