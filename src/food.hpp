#ifndef PROTEINPICK_FOOD_HPP
#define PROTEINPICK_FOOD_HPP

#include <cstddef>
#include <iosfwd>
#include <string>
#include <vector>

struct Food {
    std::string code;
    std::string name;
    std::string brand;
    double protein;
    double calories;
    double score;
};

// Indices avoid repeatedly moving variable-length names during either sort.
using FoodIndices = std::vector<std::size_t>;
struct FoodOrder {
    const std::vector<Food>& foods;
    bool operator()(std::size_t left, std::size_t right) const;
};

std::vector<Food> readFoods(std::istream& input);
std::vector<Food> loadFoods(const std::string& path);
FoodIndices allIndices(std::size_t count);
void mergeSort(FoodIndices& indices, const FoodOrder& before);
void heapSort(FoodIndices& indices, const FoodOrder& before);
FoodIndices findFoods(const std::vector<Food>& foods, const FoodIndices& ranked,
                     const std::string& keyword, std::size_t limit = 10);
bool isPermutation(const FoodIndices& indices, std::size_t count);

#endif
