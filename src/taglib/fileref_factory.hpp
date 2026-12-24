#pragma once
#include <Python.h>
#include <taglib/fileref.h>
#include <taglib/tfilestream.h>

namespace TagLib {
    //! A FileRef together with its stream, which a FileRef does not own.
    struct StreamFileRef {
        explicit StreamFileRef(FileName name) : stream(name) {}
        FileStream stream;  // declared first, hence destroyed after ref
        FileRef ref;
    };

    //! Open the file at a Python path object (str).
    /*!
     * This method provides a platform-independent interface to the Cython taglib extension.
     *
     * \param path_obj A Python str object representing the file path.
     * \return A pointer to a valid StreamFileRef, or nullptr with a Python exception
     *         set: the matching subclass of OSError (e.g. FileNotFoundError) if the
     *         system reported an error, otherwise a plain OSError.
     *
    */
    StreamFileRef* make_fileref(PyObject* path_obj) noexcept;
}
