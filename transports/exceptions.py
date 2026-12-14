



class TransportError(Exception):
    pass


class TransportConnectionError(TransportError):
    pass


class TransportAuthenticationError(TransportError):
    pass


class TransportTimeoutError(TransportError):
    pass

class TransportBufferError(TransportError):
    pass

