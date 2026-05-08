# Stub: original facebook SDK is Py2-only and not needed for offline boot.
class Facebook:
    def __init__(self, *a, **kw):
        self.session_key=None; self.secret=None; self.uid=None
        class _S:
            def publish(self,*a,**kw): pass
        self.stream = _S()
def __getattr__(name):
    return Facebook
