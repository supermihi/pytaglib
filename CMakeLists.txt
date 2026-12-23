cmake_minimum_required(VERSION 3.26...3.31)
project(pytaglib LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(
  Python
  COMPONENTS Interpreter Development.Module ${SKBUILD_SABI_COMPONENT}
  REQUIRED)

# TagLib comes from CMAKE_PREFIX_PATH or the system, or is built statically with
# -DPYTAGLIB_BUNDLE_TAGLIB=ON (see README). The bundled build is installed outside the
# per-build directory and reused by later builds; its build tree is not, as it records
# absolute tool paths (e.g. ninja from an isolated build env) that are gone later.
option(PYTAGLIB_BUNDLE_TAGLIB "Download and build a static TagLib" OFF)
set(PYTAGLIB_BUNDLE_PREFIX "${PROJECT_SOURCE_DIR}/build/bundled-taglib"
    CACHE PATH "Where the bundled TagLib is installed and looked up for reuse")
if(PYTAGLIB_BUNDLE_TAGLIB)
  set(bundle_prefix "${PYTAGLIB_BUNDLE_PREFIX}")
  set(bundle_args -DCMAKE_BUILD_TYPE=Release "-DCMAKE_INSTALL_PREFIX=${bundle_prefix}")
  # reuse the installation only if it was built from the same recipe and arguments
  file(SHA256 "${PROJECT_SOURCE_DIR}/bundled-taglib/CMakeLists.txt" recipe_hash)
  set(bundle_stamp_file "${bundle_prefix}/pytaglib-bundle.stamp")
  set(bundle_stamp "${recipe_hash} ${bundle_args}")
  set(old_stamp "")
  if(EXISTS "${bundle_stamp_file}")
    file(READ "${bundle_stamp_file}" old_stamp)
  endif()
  if(old_stamp STREQUAL bundle_stamp)
    message(STATUS "Using bundled TagLib in ${bundle_prefix}")
  else()
    message(STATUS "Building bundled TagLib into ${bundle_prefix}")
    file(REMOVE_RECURSE "${bundle_prefix}")
    set(bundle_build_dir "${CMAKE_BINARY_DIR}/bundled-taglib")
    execute_process(
      COMMAND ${CMAKE_COMMAND} -S "${PROJECT_SOURCE_DIR}/bundled-taglib"
              -B "${bundle_build_dir}" ${bundle_args} COMMAND_ERROR_IS_FATAL ANY)
    execute_process(
      COMMAND ${CMAKE_COMMAND} --build "${bundle_build_dir}" --config Release --parallel
      COMMAND_ERROR_IS_FATAL ANY)
    file(WRITE "${bundle_stamp_file}" "${bundle_stamp}")
  endif()
  list(PREPEND CMAKE_PREFIX_PATH "${bundle_prefix}")

  # A static TagLib needs zlib (compressed ID3v2 frames), but its CMake config does not
  # carry it. Use the static zlib installed next to it. (A shared TagLib, as used with
  # a system installation, brings in zlib itself.)
  find_package(ZLIB CONFIG COMPONENTS static REQUIRED)
  if(NOT TARGET ZLIB::ZLIB)
    add_library(ZLIB::ZLIB ALIAS ZLIB::ZLIBSTATIC)
  endif()
  set(extra_libs ZLIB::ZLIB)
endif()

find_package(TagLib 2.0 CONFIG REQUIRED)

include(UseCython)
cython_transpile(src/taglib/_taglib.pyx LANGUAGE CXX OUTPUT_VARIABLE taglib_cpp)

python_add_library(_taglib MODULE WITH_SOABI "${taglib_cpp}" src/taglib/fileref_factory.cpp)
target_include_directories(_taglib PRIVATE src/taglib)
target_link_libraries(_taglib PRIVATE TagLib::tag ${extra_libs})

install(TARGETS _taglib DESTINATION taglib)
