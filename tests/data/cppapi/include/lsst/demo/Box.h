#ifndef LSST_DEMO_BOX_H
#define LSST_DEMO_BOX_H

namespace lsst {
/// Demonstration package.
namespace demo {

/// An integer box.
class Box {
public:
    /// A corner of the box.
    struct Corner {
        int x;  ///< Column.
    };

    /// Construct a box with a width.
    explicit Box(int width);

    /// Width of the box (see @sphinxref{demo-widths} and @sphinxref{demo-widths,its conventions}).
    int getWidth() const;

    void undocumented();

protected:
    /// Set the width.
    void setWidth(int width);

private:
    int _width;
};

/**
 * Whether two boxes have the same width.
 *
 * @relatesalso Box
 */
bool operator==(Box const& a, Box const& b);

/// A box with a label.
class LabeledBox : public Box {
public:
    explicit LabeledBox(int width);
};

/// An N-dimensional point.
template <typename T, int N>
class Point {
public:
    T x;  ///< First coordinate.
};

/// A 2-d point.
template <typename T>
class Point<T, 2> {
public:
    T x;  ///< First coordinate.
    T y;  ///< Second coordinate.
};

/// Add two numbers, with `markup` and *emphasis*.
int add(int a, int b);

/// Twice a value.
template <typename T>
T twice(T value);

namespace detail {

/// An implementation detail.
class Hidden {};

}  // namespace detail

namespace {

int anonymous = 0;

}  // namespace

/// Geometry helpers.
namespace geom {

/// Unit of an angle.
enum class AngleUnit { radians, degrees };

}  // namespace geom

}  // namespace demo
}  // namespace lsst

#endif
