// Anytime MAPF-LNS replanner for a Flatland disruption.
//
// The solver builds a feasible plan (by prioritized planning or by delay
// propagation from the previous plan) and then improves it with large
// neighbourhood search: each iteration releases a group of trains, replans them
// one by one in a chosen order against the others, and keeps the result when the
// total delay does not get worse. Every improvement is logged with its time, which
// gives the anytime curve of total delay against computation time.

#pragma once

#include <memory>
#include <optional>
#include <unordered_map>
#include <vector>

#include "rail_recovery/rail_graph.hpp"
#include "rail_recovery/random.hpp"
#include "rail_recovery/reservation_table.hpp"
#include "rail_recovery/types.hpp"

namespace rail_recovery {

class RepairSolver {
 public:
  // `horizon` is the latest time step a single-train search may use. It is
  // extended automatically when the initial solution ends later.
  RepairSolver(std::shared_ptr<const RailGraph> graph, std::vector<AgentSpec> agents,
               int current_time, int horizon);

  SolveResult solve(InitialSolution initial, const LnsSettings& settings);

  int current_time() const { return current_time_; }
  int horizon() const { return horizon_; }
  const std::vector<AgentSpec>& agents() const { return agents_; }

 private:
  const std::vector<int>& distances(int target_cell);
  int start_state(int agent) const;
  std::optional<Path> plan_single(int agent, int max_expansions);

  bool build_prioritized(Random& random, int max_expansions);
  bool build_delay_propagation(std::string* error);

  std::vector<int> select_neighbourhood(int size, NeighbourhoodStrategy strategy,
                                        Random& random);
  void order_group(std::vector<int>& group, ReplanOrder order, Random& random) const;

  long long delay_of(int agent) const;
  long long total_delay() const;

  std::shared_ptr<const RailGraph> graph_;
  std::vector<AgentSpec> agents_;
  int current_time_;
  int horizon_;

  std::vector<int> active_;           // indices of trains that still need a plan
  std::vector<int> free_flow_;        // earliest possible arrival of each train alone
  std::unordered_map<int, std::vector<int>> distance_cache_;

  std::vector<Path> paths_;
  ReservationTable reservations_;
  long long sum_of_costs_ = 0;
};

}  // namespace rail_recovery
