package main

import (
	"fmt"
	"os"
	"strings"
)

func main() {
	counts := map[string]int{}
	for _, word := range strings.Split(os.Args[1], ",") {
		counts[word]++
	}
	fmt.Printf("%d,%d,%d\n", counts["red"], counts["blue"], counts["green"])
}
