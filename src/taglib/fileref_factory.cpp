#include "fileref_factory.hpp"
#include <memory>
#ifdef _WIN32
#include <windows.h>
#else
#include <cerrno>
#endif


namespace TagLib {
namespace {

#ifdef _WIN32
int get_system_error() { return static_cast<int>(GetLastError()); }
void clear_system_error() { SetLastError(0); }
#else
int get_system_error() { return errno; }
void clear_system_error() { errno = 0; }
#endif

// Return the system error that prevents reading from a newly opened stream, or 0.
int check_readable(FileStream& stream) {
    if (!stream.isOpen()) return get_system_error();
    // on Unix, a directory can be opened, only reading it fails
    clear_system_error();
    const bool empty = stream.readBlock(1).isEmpty();
    const int error = empty ? get_system_error() : 0;  // no error: file is empty
    stream.seek(0);
    return error;
}

// Open the file without holding the GIL (or, in free-threaded Python, while being
// detached), so that other Python threads can run while TagLib parses it.
// Returns nullptr on failure; error is then the system error code, or 0 if the file is
// readable, but not by TagLib.
StreamFileRef* open_without_gil(FileName name, int& error) noexcept {
    std::unique_ptr<StreamFileRef> file;
    error = 0;
    Py_BEGIN_ALLOW_THREADS
    try {
        file = std::make_unique<StreamFileRef>(name);
        error = check_readable(file->stream);
        if (error == 0) file->ref = FileRef(&file->stream);
        if (file->ref.isNull()) file.reset();
    } catch (...) {
        file.reset();
    }
    Py_END_ALLOW_THREADS
    return file.release();
}

void set_open_error(PyObject* path_obj, int error) {
    if (error == 0) {
        PyErr_Format(PyExc_OSError,
                     "Could not read file %R: unsupported format or invalid content",
                     path_obj);
        return;
    }
#ifdef _WIN32
    PyErr_SetExcFromWindowsErrWithFilenameObject(PyExc_OSError, error, path_obj);
#else
    errno = error;
    PyErr_SetFromErrnoWithFilenameObject(PyExc_OSError, path_obj);
#endif
}

void set_path_error(PyObject* path_obj) {
    PyErr_Clear();
    PyErr_Format(PyExc_OSError, "Could not read file %R: invalid path", path_obj);
}
}  // namespace

StreamFileRef* make_fileref(PyObject* path_obj) noexcept {
    int error = 0;
#ifdef _WIN32        // Windows: convert Python str to wchar_t*
    wchar_t* wchar_path = PyUnicode_AsWideCharString(path_obj, nullptr);
    if (!wchar_path) {
        set_path_error(path_obj);
        return nullptr;
    }
    StreamFileRef* file_ref = open_without_gil(FileName(wchar_path), error);
    PyMem_Free(wchar_path);
#else
    // Unix: encode Python str to UTF-8 bytes
    PyObject* utf8_bytes = PyUnicode_AsUTF8String(path_obj);
    if (!utf8_bytes) {
        set_path_error(path_obj);
        return nullptr;
    }
    StreamFileRef* file_ref = open_without_gil(PyBytes_AsString(utf8_bytes), error);
    Py_DECREF(utf8_bytes);
#endif
    if (!file_ref) set_open_error(path_obj, error);
    return file_ref;
}
}
