// Minimal native TagLib counterpart of the operations benchmarked in
// benchmarks/test_tagging.py. Compiled into a shared library and called via ctypes,
// so the numbers show up in the same pytest-benchmark tables as the Python libraries.
//
// Each function deliberately mirrors what pytaglib does internally (same FileRef
// constructor arguments, PropertyMap round-trip), so the result is a lower bound for
// pytaglib: the difference is the cost of the Python wrapper.

#include <taglib/audioproperties.h>
#include <taglib/fileref.h>
#include <taglib/tpropertymap.h>
#include <taglib/tvariant.h>

using namespace TagLib;

extern "C" {

// Open file, read all tags and the length. Returns number of tags, or -1 on error.
int bench_read(const char *path) {
  FileRef f(path, true, AudioProperties::Average);
  if (f.isNull()) return -1;
  PropertyMap tags = f.properties();
  volatile int length = f.audioProperties()->lengthInMilliseconds();
  (void)length;
  return static_cast<int>(tags.size());
}

// Open file and read the first embedded picture. Returns its size, or -1 on error.
int bench_read_picture(const char *path) {
  FileRef f(path, true, AudioProperties::Average);
  if (f.isNull()) return -1;
  PropertyMap tags = f.properties();  // pytaglib always reads all tags on open
  List<VariantMap> pictures = f.complexProperties("PICTURE");
  if (pictures.isEmpty()) return -1;
  return static_cast<int>(pictures.front().value("data").toByteVector().size());
}

// Open file, replace the title and save. Returns 0 on success, -1 on error.
int bench_write_title(const char *path, const char *title) {
  FileRef f(path, true, AudioProperties::Average);
  if (f.isNull()) return -1;
  PropertyMap tags = f.properties();
  tags.replace("TITLE", StringList(String(title, String::UTF8)));
  f.setProperties(tags);
  return f.save() ? 0 : -1;
}

}  // extern "C"
