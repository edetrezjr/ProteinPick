#include "benchmark.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>

namespace {
using Clock = std::chrono::steady_clock;
using SortFunction = void (*)(FoodIndices&, const FoodOrder&);

double measure(SortFunction sort, FoodIndices& indices, const FoodOrder& order) {
    const auto begin = Clock::now();
    sort(indices, order);
    const auto end = Clock::now();
    return std::chrono::duration<double, std::milli>(end - begin).count();
}

double median(std::array<double, 5> times) {
    // Five values: insertion sort avoids using a required algorithm for summaries.
    for (std::size_t i = 1; i < times.size(); ++i) {
        const double value = times[i];
        std::size_t j = i;
        while (j > 0 && value < times[j - 1]) {
            times[j] = times[j - 1];
            --j;
        }
        times[j] = value;
    }
    return times[2];
}
} // namespace

void runBenchmarks(const std::vector<Food>& foods, const std::string& directory) {
    if (foods.size() < 100000) throw std::runtime_error("benchmark incomplete: need at least 100,000 valid products");
    std::filesystem::create_directories(directory);
    std::ofstream raw(directory + "/trials.csv");
    std::ofstream summary(directory + "/summary.csv");
    if (!raw || !summary) throw std::runtime_error("cannot write benchmark CSVs in " + directory);
    raw << "records,trial,seed,first,merge_ms,heap_ms,sorted,preserved,output_match\n" << std::fixed << std::setprecision(6);
    summary << "records,merge_median_ms,heap_median_ms,output_match\n" << std::fixed << std::setprecision(6);
    const FoodOrder order{foods};
    std::size_t pairNumber = 0;
    std::cout << "Five trials per algorithm; sorting time only (milliseconds).\n";
    for (std::size_t count : {std::size_t{10000}, std::size_t{50000}, std::size_t{100000}}) {
        std::array<double, 5> mergeTimes{}, heapTimes{};
        for (std::size_t trial = 0; trial < 5; ++trial, ++pairNumber) {
            const auto seed = static_cast<std::uint32_t>(3530 + count + trial);
            auto initial = allIndices(count);
            std::mt19937 generator(seed);
            std::shuffle(initial.begin(), initial.end(), generator);
            if (std::is_sorted(initial.begin(), initial.end(), order))
                throw std::runtime_error("benchmark input unexpectedly already sorted");
            auto mergeInput = initial;
            auto heapInput = initial;
            const bool mergeFirst = pairNumber % 2 == 0;
            if (mergeFirst) {
                mergeTimes[trial] = measure(mergeSort, mergeInput, order);
                heapTimes[trial] = measure(heapSort, heapInput, order);
            } else {
                heapTimes[trial] = measure(heapSort, heapInput, order);
                mergeTimes[trial] = measure(mergeSort, mergeInput, order);
            }
            const bool sorted = std::is_sorted(mergeInput.begin(), mergeInput.end(), order) &&
                                std::is_sorted(heapInput.begin(), heapInput.end(), order);
            const bool preserved = isPermutation(mergeInput, count) && isPermutation(heapInput, count);
            bool match = mergeInput.size() == heapInput.size();
            if (preserved) {
                for (std::size_t i = 0; i < count; ++i)
                    if (foods[mergeInput[i]].code != foods[heapInput[i]].code) match = false;
            } else { match = false; }
            raw << count << ',' << trial + 1 << ',' << seed << ',' << (mergeFirst ? "merge" : "heap") << ','
                << mergeTimes[trial] << ',' << heapTimes[trial] << ',' << sorted << ',' << preserved << ',' << match << '\n';
            if (!sorted || !preserved || !match) throw std::runtime_error("BENCHMARK VERIFICATION FAILED; results incomplete");
        }
        const double mergeMedian = median(mergeTimes), heapMedian = median(heapTimes);
        summary << count << ',' << mergeMedian << ',' << heapMedian << ",1\n";
        std::cout << count << " records: merge " << std::fixed << std::setprecision(3) << mergeMedian
                  << " ms; heap " << heapMedian << " ms; ordered IDs MATCH; sortedness and preservation PASS\n";
    }
    raw.flush();
    summary.flush();
    if (!raw || !summary) throw std::runtime_error("I/O failure saving benchmark results");
    std::cout << "Saved " << directory << "/trials.csv and " << directory << "/summary.csv\n";
}
