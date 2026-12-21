"""Windows Job Objects: end a worker's whole process tree even after the worker itself has exited."""
import ctypes
import time

KILL_ON_CLOSE = 0x2000
EXTENDED_LIMITS, ACCOUNTING = 9, 1


class BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", ctypes.c_uint32),
                ("min_working_set", ctypes.c_size_t), ("max_working_set", ctypes.c_size_t),
                ("active_limit", ctypes.c_uint32), ("affinity", ctypes.c_size_t),
                ("priority", ctypes.c_uint32), ("scheduling", ctypes.c_uint32)]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", BasicLimits), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


class Accounting(ctypes.Structure):
    _fields_ = [("times", ctypes.c_int64 * 4), ("faults", ctypes.c_uint32), ("total", ctypes.c_uint32),
                ("active", ctypes.c_uint32), ("terminated", ctypes.c_uint32)]


class Job:
    """Holds a process and everything it starts. Windows ends them all if this helper dies."""

    def __init__(self, process_handle):
        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        self.api.CreateJobObjectW.restype = ctypes.c_void_p
        self.handle = ctypes.c_void_p(self.api.CreateJobObjectW(None, None))
        limits = ExtendedLimits()
        limits.basic.flags = KILL_ON_CLOSE
        if not (self.handle
                and self.api.SetInformationJobObject(self.handle, EXTENDED_LIMITS, ctypes.byref(limits),
                                                     ctypes.sizeof(limits))
                and self.api.AssignProcessToJobObject(self.handle, ctypes.c_void_p(int(process_handle)))):
            error = ctypes.get_last_error()
            self.api.CloseHandle(self.handle)
            raise ctypes.WinError(error)

    def active(self):
        usage = Accounting()
        if not self.api.QueryInformationJobObject(self.handle, ACCOUNTING, ctypes.byref(usage),
                                                  ctypes.sizeof(usage), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return usage.active

    def end(self, grace):
        """Terminate every process in the job and wait, within a bound, until none is left."""
        try:
            self.api.TerminateJobObject(self.handle, 1)
            deadline = time.monotonic() + grace
            while self.active() and time.monotonic() < deadline:
                time.sleep(0.05)
        finally:
            self.api.CloseHandle(self.handle)
