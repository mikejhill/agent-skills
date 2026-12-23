"""Upload a release package to the registry."""


def upload(send, package):
    """Send the package once and report whether it worked."""
    return send(package)
