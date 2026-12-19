#include "lsst/demo/Box.h"

namespace lsst {
namespace demo {

template <typename T>
T twice(T value) {
    return 2 * value;
}

template int twice<int>(int);

}  // namespace demo
}  // namespace lsst
