# Downloads and builds static zlib, utfcpp and TagLib and installs them into
# CMAKE_INSTALL_PREFIX. Not meant to be used directly: the main CMakeLists.txt runs it
# when configured with -DPYTAGLIB_BUNDLE_TAGLIB=ON.
cmake_minimum_required(VERSION 3.26...3.31)
project(pytaglib-bundled-taglib NONE)

set(TAGLIB_VERSION 2.3.2)
set(TAGLIB_SHA256 3ca2d8afaa7f1cf7f6ed10e511ebc368bfacd6dcaa3dbfa690b89e502e8963dc)
set(UTFCPP_VERSION 4.2.0)
set(UTFCPP_SHA256 54a8e96ea835a7359e8e53d03e30e9833d51350cc4615ff53f8449ef19ee46ab)
set(ZLIB_VERSION 1.4)
set(ZLIB_SHA256 4f11c512053d7bab8d9e9b89bde3575add3e4c50a383b42ef6cb837035fc5a7c)

include(ExternalProject)
set_directory_properties(PROPERTIES EP_BASE "${PROJECT_BINARY_DIR}/ep")

set(common_args
    -DCMAKE_BUILD_TYPE=${CMAKE_BUILD_TYPE}
    -DCMAKE_INSTALL_PREFIX=${CMAKE_INSTALL_PREFIX}
    -DCMAKE_INSTALL_LIBDIR=lib
    -DCMAKE_POSITION_INDEPENDENT_CODE=ON
    -DBUILD_SHARED_LIBS=OFF)

ExternalProject_Add(
  zlib
  URL https://github.com/madler/zlib/releases/download/v${ZLIB_VERSION}/zlib-${ZLIB_VERSION}.tar.xz
  URL_HASH SHA256=${ZLIB_SHA256}
  DOWNLOAD_EXTRACT_TIMESTAMP ON
  CMAKE_ARGS ${common_args} -DZLIB_BUILD_SHARED=OFF -DZLIB_BUILD_TESTING=OFF)

ExternalProject_Add(
  utfcpp
  URL https://github.com/nemtrif/utfcpp/archive/refs/tags/v${UTFCPP_VERSION}.tar.gz
  URL_HASH SHA256=${UTFCPP_SHA256}
  DOWNLOAD_EXTRACT_TIMESTAMP ON
  CMAKE_ARGS ${common_args})

if(WIN32)
  set(zlib_library "${CMAKE_INSTALL_PREFIX}/lib/libzs.lib")
  # let MSBuild compile the source files of a target in parallel
  list(APPEND common_args -DCMAKE_VS_GLOBALS=UseMultiToolTask=true)
else()
  set(zlib_library "${CMAKE_INSTALL_PREFIX}/lib/libz.a")
endif()

ExternalProject_Add(
  taglib
  DEPENDS zlib utfcpp
  URL https://github.com/taglib/taglib/releases/download/v${TAGLIB_VERSION}/taglib-${TAGLIB_VERSION}.tar.gz
  URL_HASH SHA256=${TAGLIB_SHA256}
  DOWNLOAD_EXTRACT_TIMESTAMP ON
  # the install step builds, too; with a separate build step, MSBuild compiles all twice
  BUILD_COMMAND ""
  CMAKE_ARGS ${common_args}
             -DCMAKE_PREFIX_PATH=${CMAKE_INSTALL_PREFIX}
             -DZLIB_INCLUDE_DIR=${CMAKE_INSTALL_PREFIX}/include
             -DZLIB_LIBRARY=${zlib_library}
             -DBUILD_TESTING=OFF
             -DBUILD_BINDINGS=OFF
             -DBUILD_EXAMPLES=OFF)
