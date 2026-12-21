#include "fileref_factory.hpp"
#include <taglib/fileref.h>
#include <taglib/tiostream.h>
#include <taglib/audioproperties.h>
#include <Python.h>


namespace TagLib {
namespace {
// Open the file without holding the GIL (or, in free-threaded Python, while being
// detached), so that other Python threads can run while TagLib parses it.
FileRef* open_without_gil(FileName name) noexcept {
    FileRef* file_ref = nullptr;
    Py_BEGIN_ALLOW_THREADS
    try {
        file_ref = new FileRef(name, true, TagLib::AudioProperties::ReadStyle::Average);
    } catch (...) {
        file_ref = nullptr;
    }
    Py_END_ALLOW_THREADS
    return file_ref;
}
}  // namespace

FileRef* make_fileref(PyObject* path_obj) noexcept {
    if (!path_obj) return nullptr;
#ifdef _WIN32        // Windows: convert Python str to wchar_t*
    wchar_t* wchar_path = PyUnicode_AsWideCharString(path_obj, nullptr);
    if (!wchar_path) {
        PyErr_Clear();
        return nullptr;
    }
    FileRef* file_ref = open_without_gil(FileName(wchar_path));
    PyMem_Free(wchar_path);
    return file_ref;
#else
    // Unix: encode Python str to UTF-8 bytes
    PyObject* utf8_bytes = PyUnicode_AsUTF8String(path_obj);
    if (!utf8_bytes) {
        PyErr_Clear();
        return nullptr;
    }
    FileRef* file_ref = open_without_gil(PyBytes_AsString(utf8_bytes));
    Py_DECREF(utf8_bytes);
    return file_ref;
#endif
}
}
