cmake_minimum_required(VERSION 3.20)

project(rail_recovery_core
  VERSION 0.1.0
  DESCRIPTION "C++ core and Python bindings for the MAPF-LNS replanner"
  LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# pybind11 is found from the active Python environment:
#   pip install "pybind11>=3.0"
#   cmake -S cpp -B build -Dpybind11_DIR="$(python -m pybind11 --cmakedir)"
find_package(Python 3.10 COMPONENTS Interpreter Development.Module REQUIRED)
find_package(pybind11 CONFIG REQUIRED)

pybind11_add_module(_lns_core src/bindings.cpp)
target_compile_definitions(_lns_core PRIVATE RAIL_RECOVERY_CORE_VERSION="${PROJECT_VERSION}")

if(MSVC)
  target_compile_options(_lns_core PRIVATE /W4)
else()
  target_compile_options(_lns_core PRIVATE -Wall -Wextra -Wpedantic)
endif()
