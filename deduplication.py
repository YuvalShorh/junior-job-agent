import hashlib


def normalize_text(text: str) -> str:

    text = text.lower()

    text = " ".join(text.split())

    return text


def generate_hash(text: str) -> str:

    normalized_text = normalize_text(text)

    encoded_text = normalized_text.encode("utf-8")

    hash_object = hashlib.sha256(encoded_text)

    return hash_object.hexdigest()