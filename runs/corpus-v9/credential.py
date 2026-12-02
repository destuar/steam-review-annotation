"""Store the production key separately from the development study key on macOS."""
import ctypes as c
import getpass
import sys

SERVICE = b"Steam Review Annotation - V9 Corpus"
ACCOUNT = b"corpus-api-key"


def keychain(*, replace=False):
    if sys.platform != "darwin":
        raise ValueError("Set OPENAI_CORPUS_API_KEY privately on this platform.")
    sec = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
    prefix = [c.c_void_p, c.c_uint32, c.c_char_p, c.c_uint32, c.c_char_p]
    identity = (None, len(SERVICE), SERVICE, len(ACCOUNT), ACCOUNT)
    lookup = sec.SecKeychainFindGenericPassword
    lookup.argtypes = prefix + [c.POINTER(c.c_uint32), c.POINTER(c.c_void_p), c.POINTER(c.c_void_p)]
    length, secret, item = c.c_uint32(), c.c_void_p(), c.c_void_p()
    status = lookup(*identity, c.byref(length), c.byref(secret), c.byref(item))
    if status not in (0, -25300):
        raise ValueError(f"Keychain lookup failed ({status}).")
    try:
        if not replace:
            if status:
                raise ValueError("Enter the new corpus key first using credential.py in Terminal.")
            return c.string_at(secret, length.value).decode()
        key = getpass.getpass("Paste the NEW OpenAI key for the V9 corpus run and press Return (hidden): ").strip()
        if not key.startswith("sk-") or any(ch.isspace() for ch in key) or len(key) < 20:
            raise ValueError("Expected a full OpenAI secret key.")
        data = key.encode()
        if status == -25300:
            add = sec.SecKeychainAddGenericPassword
            add.argtypes = prefix + [c.c_uint32, c.c_char_p, c.c_void_p]
            result = add(*identity, len(data), data, None)
        else:
            modify = sec.SecKeychainItemModifyAttributesAndData
            modify.argtypes = [c.c_void_p, c.c_void_p, c.c_uint32, c.c_char_p]
            result = modify(item, None, len(data), data)
        if result:
            raise ValueError(f"Keychain update failed ({result}).")
    finally:
        if secret.value:
            sec.SecKeychainItemFreeContent.argtypes = [c.c_void_p, c.c_void_p]
            sec.SecKeychainItemFreeContent(None, secret)
        if item.value:
            core = c.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
            core.CFRelease.argtypes = [c.c_void_p]
            core.CFRelease(item)


if __name__ == "__main__":
    if not sys.stdin.isatty():
        sys.exit("Open this command in a private interactive Terminal.")
    try:
        keychain(replace=True)
    except (ValueError, EOFError, KeyboardInterrupt) as exc:
        sys.exit(str(exc) or "Key entry cancelled.")
    print("Corpus key saved in your login Keychain. You may close this window.")
