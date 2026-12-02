#include "food.hpp"

#include <algorithm>
#include <iostream>
#include <random>
#include <sstream>
#include <stdexcept>

namespace {
int checks = 0;
void check(bool condition, const std::string& message) {
    ++checks;
    if (!condition) throw std::runtime_error(message);
}
const std::string header = "code\tproduct_name\tbrands\tproteins_100g\tenergy-kcal_100g\n";

void checkSorts(const std::vector<Food>& foods, const FoodIndices& input) {
    const FoodOrder order{foods};
    auto reference = input;
    std::sort(reference.begin(), reference.end(), order); // Independent test oracle only.
    for (auto sort : {mergeSort, heapSort}) {
        auto actual = input;
        sort(actual, order);
        check(actual == reference, "sort differs from independent ordering");
        check(isPermutation(actual, foods.size()), "sort lost or duplicated records");
    }
}

void expectParseFailure(const std::string& contents) {
    std::istringstream input(contents);
    bool failed = false;
    try { (void)readFoods(input); }
    catch (const std::exception&) { failed = true; }
    check(failed, "malformed dataset was accepted");
}

void sortingTests() {
    checkSorts({}, {});
    checkSorts({{"01", "Only", "Brand", 0, 10, 0}}, {0});
    const std::vector<Food> foods = {
        {"20", "Chicken", "A", 20, 100, 20},
        {"03", "chicken breast", "B", 20, 100, 20},
        {"003", "Rice", "C", 10, 100, 10},
        {"00", "Zero", "D", 0, 100, 0}};
    auto indices = allIndices(foods.size());
    checkSorts(foods, indices);
    mergeSort(indices, FoodOrder{foods});
    check(indices == FoodIndices({1, 0, 2, 3}), "ID tie-breaking or zero protein incorrect");
    checkSorts(foods, indices);
    std::reverse(indices.begin(), indices.end());
    checkSorts(foods, indices);
    indices = FoodIndices{1, 0, 2, 3};
    check(findFoods(foods, indices, "CHICKEN") == FoodIndices({1, 0}), "case-insensitive search");
    check(findFoods(foods, indices, "") == indices, "blank search");
    check(findFoods(foods, indices, "no such food").empty(), "no matches");
    check(findFoods(foods, indices, "", 1) == FoodIndices({1}), "search limit");
    check(findFoods(foods, indices, "", 0).empty(), "zero search limit");
    check(!isPermutation({0, 0}, 2), "duplicate detection");
    check(!isPermutation({0, 2}, 2), "out-of-range detection");
    check(!isPermutation({0}, 2), "lost record detection");

    std::mt19937 generator(3530);
    std::vector<Food> randomFoods;
    for (int i = 0; i < 1024; ++i) {
        const double protein = static_cast<double>(generator() % 21);
        randomFoods.push_back({std::to_string(i), "Food", "Brand", protein, 100, protein});
    }
    auto randomIndices = allIndices(randomFoods.size());
    for (int trial = 0; trial < 30; ++trial) {
        std::shuffle(randomIndices.begin(), randomIndices.end(), generator);
        checkSorts(randomFoods, randomIndices);
    }
}

void parsingTests() {
    std::istringstream input(header + "001\tA \"quoted, name\"\\twith\\nlines\\\\end\t\t0\t25\n");
    const auto foods = readFoods(input);
    check(foods.size() == 1 && foods[0].code == "001", "leading zero ID");
    check(foods[0].name == "A \"quoted, name\"\twith\nlines\\end", "quoted and escaped name");
    check(foods[0].brand == "Unknown brand" && foods[0].score == 0, "missing brand or zero protein");
    expectParseFailure("");
    expectParseFailure("wrong header\n");
    expectParseFailure(header);
    expectParseFailure(header + "\tName\tBrand\t1\t100\n");
    expectParseFailure(header + "1\t \tBrand\t1\t100\n");
    expectParseFailure(header + "1\tName\tBrand\t1\n");
    expectParseFailure(header + "1\tName\\x\tBrand\t1\t100\n");
    expectParseFailure(header + "1\tName\tBrand\t1\t100\n1\tOther\tBrand\t2\t100\n");
    for (const std::string number : {"", "NaN", "inf", "1e999", "-1", "101", "1junk", "1_0", "0x10", "1 2"})
        expectParseFailure(header + "1\tName\tBrand\t" + number + "\t100\n");
    for (const std::string number : {"", "0", "-1", "nan", "inf", "1001", "1e999", "1"})
        expectParseFailure(header + "1\tName\tBrand\t10\t" + number + "\n");
}
} // namespace

int main() {
    try {
        sortingTests();
        parsingTests();
        std::cout << "PASS: " << checks << " C++ checks (active even with NDEBUG).\n";
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
