#include "food.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <numeric>
#include <stdexcept>
#include <unordered_set>

namespace {
const std::string header = "code\tproduct_name\tbrands\tproteins_100g\tenergy-kcal_100g";

// Prepared TSV has exactly five columns. Within each column only \\, \t,
// \n and \r escapes are allowed. Quotes and commas are ordinary characters.
std::vector<std::string> decodeLine(const std::string& line) {
    std::vector<std::string> fields(1);
    for (std::size_t i = 0; i < line.size(); ++i) {
        const char ch = line[i];
        if (ch == '\t') {
            fields.emplace_back();
        } else if (ch == '\\') {
            if (++i == line.size()) throw std::runtime_error("unfinished escape");
            switch (line[i]) {
                case '\\': fields.back() += '\\'; break;
                case 't': fields.back() += '\t'; break;
                case 'n': fields.back() += '\n'; break;
                case 'r': fields.back() += '\r'; break;
                default: throw std::runtime_error("unknown escape");
            }
        } else {
            fields.back() += ch;
        }
    }
    if (fields.size() != 5) throw std::runtime_error("expected five tab-separated columns");
    return fields;
}

double parseNumber(const std::string& text) {
    if (text.empty() || text.find_first_not_of("0123456789.eE+-") != std::string::npos)
        throw std::runtime_error("missing or invalid decimal number");
    std::size_t used = 0;
    double value = 0;
    try { value = std::stod(text, &used); }
    catch (const std::exception&) { throw std::runtime_error("invalid or out-of-range number"); }
    if (used != text.size() || !std::isfinite(value)) throw std::runtime_error("invalid finite number");
    return value;
}

bool hasText(const std::string& text) {
    return text.find_first_not_of(" \t\r\n") != std::string::npos;
}

std::string lowercase(std::string text) {
    // ASCII case folding; UTF-8 bytes outside ASCII are preserved unchanged.
    for (char& ch : text)
        if (ch >= 'A' && ch <= 'Z') ch = static_cast<char>(ch + ('a' - 'A'));
    return text;
}

void mergeRange(FoodIndices& values, FoodIndices& buffer, std::size_t begin,
                std::size_t end, const FoodOrder& before) {
    if (end - begin < 2) return;
    const std::size_t middle = begin + (end - begin) / 2;
    mergeRange(values, buffer, begin, middle, before);
    mergeRange(values, buffer, middle, end, before);
    std::size_t left = begin, right = middle, out = begin;
    while (left < middle && right < end) {
        // Choose left for equivalent elements, preserving merge sort stability.
        buffer[out++] = before(values[right], values[left]) ? values[right++] : values[left++];
    }
    while (left < middle) buffer[out++] = values[left++];
    while (right < end) buffer[out++] = values[right++];
    for (std::size_t i = begin; i < end; ++i) values[i] = buffer[i];
}

void heapify(FoodIndices& values, std::size_t count, std::size_t root,
             const FoodOrder& before) {
    // The least preferred element is at the root; move it to the final slot.
    // Iteration rather than recursion keeps heap sort auxiliary space constant.
    while (root < count / 2) {
        std::size_t worst = root;
        const std::size_t left = 2 * root + 1;
        const std::size_t right = left + 1;
        if (before(values[worst], values[left])) worst = left;
        if (right < count && before(values[worst], values[right])) worst = right;
        if (worst == root) return;
        std::swap(values[root], values[worst]);
        root = worst;
    }
}
} // namespace

bool FoodOrder::operator()(std::size_t left, std::size_t right) const {
    if (foods[left].score != foods[right].score) return foods[left].score > foods[right].score;
    return foods[left].code < foods[right].code;
}

std::vector<Food> readFoods(std::istream& input) {
    std::string line;
    if (!std::getline(input, line)) throw std::runtime_error("empty dataset; run scripts/prepare_data.py");
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line != header) throw std::runtime_error("wrong header; expected prepared escaped TSV, not the raw OFF export");
    std::vector<Food> foods;
    std::unordered_set<std::string> codes;
    std::size_t lineNumber = 1;
    while (std::getline(input, line)) {
        ++lineNumber;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        try {
            auto fields = decodeLine(line);
            if (!hasText(fields[0]) || !hasText(fields[1])) throw std::runtime_error("missing code or name");
            const double protein = parseNumber(fields[3]);
            const double calories = parseNumber(fields[4]);
            if (protein < 0 || protein > 100 || calories <= 0 || calories > 1000 || calories < 3.5 * protein)
                throw std::runtime_error("nutrition outside documented cleaning bounds");
            if (!codes.insert(fields[0]).second) throw std::runtime_error("duplicate product code: " + fields[0]);
            if (!hasText(fields[2])) fields[2] = "Unknown brand";
            foods.push_back({fields[0], fields[1], fields[2], protein, calories, (protein / calories) * 100});
        } catch (const std::exception& error) {
            throw std::runtime_error("dataset line " + std::to_string(lineNumber) + ": " + error.what());
        }
    }
    if (input.bad()) throw std::runtime_error("I/O failure while reading dataset");
    if (foods.empty()) throw std::runtime_error("dataset has no products; run scripts/prepare_data.py");
    return foods;
}

std::vector<Food> loadFoods(const std::string& path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("cannot open '" + path + "'; run from the repository root, prepare data, or pass a dataset path");
    return readFoods(input);
}

FoodIndices allIndices(std::size_t count) {
    FoodIndices indices(count);
    std::iota(indices.begin(), indices.end(), std::size_t{0});
    return indices;
}

void mergeSort(FoodIndices& indices, const FoodOrder& before) {
    FoodIndices buffer(indices.size()); // Intrinsic allocation is inside benchmark timers.
    mergeRange(indices, buffer, 0, indices.size(), before);
}

void heapSort(FoodIndices& indices, const FoodOrder& before) {
    for (std::size_t i = indices.size() / 2; i > 0; --i) heapify(indices, indices.size(), i - 1, before);
    for (std::size_t end = indices.size(); end > 1; --end) {
        std::swap(indices[0], indices[end - 1]);
        heapify(indices, end - 1, 0, before);
    }
}

FoodIndices findFoods(const std::vector<Food>& foods, const FoodIndices& ranked,
                     const std::string& keyword, std::size_t limit) {
    FoodIndices matches;
    if (limit == 0) return matches;
    const std::string query = lowercase(keyword);
    for (std::size_t index : ranked) {
        if (query.empty() || lowercase(foods[index].name).find(query) != std::string::npos) {
            matches.push_back(index);
            if (matches.size() == limit) break;
        }
    }
    return matches;
}

bool isPermutation(const FoodIndices& indices, std::size_t count) {
    if (indices.size() != count) return false;
    std::vector<bool> seen(count, false);
    for (std::size_t index : indices) {
        if (index >= count || seen[index]) return false;
        seen[index] = true;
    }
    return true;
}
