#include "benchmark.hpp"
#include "food.hpp"

#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
std::string trim(const std::string& text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return "";
    return text.substr(first, text.find_last_not_of(" \t\r\n") - first + 1);
}

std::string displayText(std::string text) {
    // Prevent embedded ASCII controls in source labels from affecting the terminal.
    for (char& ch : text)
        if (static_cast<unsigned char>(ch) < 32 || ch == 127) ch = ' ';
    return text;
}

void interactive(const std::vector<Food>& foods) {
    auto ranked = allIndices(foods.size());
    mergeSort(ranked, FoodOrder{foods}); // One startup ranking, reused by all searches.
    std::cout << "ProteinPick — Finding Foods with More Protein per Calorie\nLoaded " << foods.size()
              << " products. Ranked once at startup with merge sort.\n"
              << "Protein (g) and energy (kcal) share OFF's reference amount: 100 g OR 100 ml,\n"
              << "depending on the product; the export does not specify which for each row.\n"
              << "Score = grams of protein per 100 kcal.\n";
    std::string choice;
    while (true) {
        std::cout << "\n1. Find foods\n2. Compare sorting algorithms\n3. Exit\nChoice: " << std::flush;
        if (!std::getline(std::cin, choice)) { std::cout << "\nGoodbye!\n"; return; }
        choice = trim(choice);
        if (choice == "3") { std::cout << "Goodbye!\n"; return; }
        if (choice == "1") {
            std::cout << "Product-name keyword (blank = all products): " << std::flush;
            std::string keyword;
            if (!std::getline(std::cin, keyword)) { std::cout << "\nGoodbye!\n"; return; }
            const auto matches = findFoods(foods, ranked, trim(keyword));
            if (matches.empty()) { std::cout << "No matching products.\n"; continue; }
            std::cout << "Top " << matches.size() << " matching products (descending score):\n";
            std::size_t rank = 0;
            for (std::size_t index : matches) {
                const auto& food = foods[index];
                std::cout << ++rank << ". " << displayText(food.name) << " | " << displayText(food.brand)
                          << "\n   Protein: " << std::fixed << std::setprecision(2) << food.protein
                          << " g | Calories: " << food.calories << " kcal | Score: " << food.score << " g/100 kcal\n";
            }
        } else if (choice == "2") {
            if (foods.size() < 100000) std::cout << "Benchmark incomplete: prepare at least 100,000 valid products first.\n";
            else runBenchmarks(foods, "results/latest");
        } else {
            std::cout << "Invalid choice. Enter 1, 2, or 3.\n";
        }
    }
}
} // namespace

int main(int argc, char* argv[]) {
    try {
        if (argc > 1 && std::string(argv[1]) == "--help") {
            std::cout << "Usage: " << argv[0] << " [prepared-dataset-path]\n       " << argv[0]
                      << " --benchmark [prepared-dataset-path] [results-directory]\nRun from repository root; default data/foods.tsv.\n";
            return 0;
        }
        const bool benchmark = argc > 1 && std::string(argv[1]) == "--benchmark";
        if (argc > (benchmark ? 4 : 2)) throw std::runtime_error("too many arguments; use --help");
        const std::string path = benchmark ? (argc > 2 ? argv[2] : "data/foods.tsv") : (argc > 1 ? argv[1] : "data/foods.tsv");
        const auto foods = loadFoods(path);
        if (benchmark) runBenchmarks(foods, argc > 3 ? argv[3] : "results/latest");
        else interactive(foods);
    } catch (const std::exception& error) {
        std::cerr << "ProteinPick error: " << error.what() << '\n';
        return 1;
    }
    return 0;
}
