// The user of the library. It only knows the header.
#include <iostream>
#include "mymath.h"

int main()
{
    std::cout << "2 + 3 = " << mymath_add(2, 3) << "\n";
    return 0;
}
