package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
)

type Rect struct{ width, height int64 }

func area(r Rect) int64      { return r.width * r.height }
func perimeter(r Rect) int64 { return 2 * (r.width + r.height) }
func main() {
	parts := strings.Split(os.Args[1], ":")
	w, _ := strconv.ParseInt(parts[0], 10, 64)
	h, _ := strconv.ParseInt(parts[1], 10, 64)
	r := Rect{w, h}
	fmt.Printf("%d:%d\n", area(r), perimeter(r))
}
