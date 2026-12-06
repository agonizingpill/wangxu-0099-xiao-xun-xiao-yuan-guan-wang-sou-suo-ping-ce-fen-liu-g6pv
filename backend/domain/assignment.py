import hmac


def arm_for(salt, visitor):
    digest = hmac.digest(bytes.fromhex(salt), visitor.encode(), "sha256")
    return "candidate" if digest[0] < 128 else "baseline"
