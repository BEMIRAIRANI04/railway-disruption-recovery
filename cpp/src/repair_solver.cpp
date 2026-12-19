#include "rail_recovery/repair_solver.hpp"

#include <algorithm>
#include <chrono>
#include <numeric>
#include <stdexcept>
#include <string>
#include <utility>

#include "rail_recovery/delay_propagation.hpp"
#include "rail_recovery/space_time_astar.hpp"

namespace rail_recovery {
namespace {

using Clock = std::chrono::steady_clock;

double seconds_since(Clock::time_point start) {
  return std::chrono::duration<double>(Clock::now() - start).count();
}

constexpr int kPrioritizedAttempts = 10;

}  // namespace

RepairSolver::RepairSolver(std::shared_ptr<const RailGraph> graph, std::vector<AgentSpec> agents,
                           int current_time, int horizon)
    : graph_(std::move(graph)),
      agents_(std::move(agents)),
      current_time_(current_time),
      horizon_(horizon),
      reservations_(graph_ ? graph_->num_cells() : 0) {
  if (!graph_) throw std::invalid_argument("RepairSolver: graph must not be null");
  const int num_agents = static_cast<int>(agents_.size());
  free_flow_.assign(num_agents, -1);
  paths_.assign(num_agents, Path{});
  for (int i = 0; i < num_agents; ++i) {
    const AgentSpec& agent = agents_[i];
    if (agent.status == AgentStatus::kDone) continue;
    if (agent.target_cell < 0 || agent.target_cell >= graph_->num_cells()) {
      throw std::invalid_argument("RepairSolver: agent " + std::to_string(agent.id) +
                                  " has a target outside the grid");
    }
    const int state = start_state(i);
    if (state < 0 || state >= graph_->num_states()) {
      throw std::invalid_argument("RepairSolver: agent " + std::to_string(agent.id) +
                                  " has an invalid start state");
    }
    const int h = distances(agent.target_cell)[state];
    if (h == kUnreachable) {
      throw std::invalid_argument("RepairSolver: agent " + std::to_string(agent.id) +
                                  " cannot reach its target");
    }
    if (agent.status == AgentStatus::kOnMap) {
      free_flow_[i] = std::max(agent.earliest_move_time - 1, current_time_) + h;
    } else {
      free_flow_[i] = std::max(agent.earliest_move_time, current_time_ + 1) + h;
    }
    active_.push_back(i);
  }
}

const std::vector<int>& RepairSolver::distances(int target_cell) {
  auto it = distance_cache_.find(target_cell);
  if (it == distance_cache_.end()) {
    it = distance_cache_.emplace(target_cell, graph_->distances_to(target_cell)).first;
  }
  return it->second;
}

int RepairSolver::start_state(int agent) const {
  const AgentSpec& spec = agents_[agent];
  return spec.status == AgentStatus::kOnMap ? spec.current_state : spec.entry_state;
}

std::optional<Path> RepairSolver::plan_single(int agent, int max_expansions) {
  const AgentSpec& spec = agents_[agent];
  SearchRequest request;
  request.agent = agent;
  request.off_map = spec.status == AgentStatus::kOffMap;
  request.start_state = start_state(agent);
  request.start_time = current_time_;
  request.earliest_move_time = spec.earliest_move_time;
  request.target_cell = spec.target_cell;
  request.horizon = horizon_;
  request.distances = &distances(spec.target_cell);
  request.max_expansions = max_expansions;
  return find_path(*graph_, reservations_, request);
}

long long RepairSolver::delay_of(int agent) const {
  return static_cast<long long>(paths_[agent].arrival_time()) - free_flow_[agent];
}

long long RepairSolver::total_delay() const {
  long long delay = 0;
  for (const int i : active_) delay += delay_of(i);
  return delay;
}

bool RepairSolver::build_prioritized(Random& random, int max_expansions) {
  std::vector<int> order = active_;
  std::sort(order.begin(), order.end(), [&](int a, int b) {
    const int travel_a = free_flow_[a] - agents_[a].earliest_move_time;
    const int travel_b = free_flow_[b] - agents_[b].earliest_move_time;
    if (agents_[a].earliest_move_time != agents_[b].earliest_move_time) {
      return agents_[a].earliest_move_time < agents_[b].earliest_move_time;
    }
    if (travel_a != travel_b) return travel_a < travel_b;
    return a < b;
  });
  for (int attempt = 0; attempt < kPrioritizedAttempts; ++attempt) {
    if (attempt > 0) random.shuffle(order);
    bool ok = true;
    for (const int i : order) {
      std::optional<Path> path = plan_single(i, max_expansions);
      if (!path) {
        ok = false;
        break;
      }
      paths_[i] = std::move(*path);
      reservations_.add_path(i, paths_[i]);
    }
    if (ok) return true;
    for (const int i : order) {
      if (!paths_[i].empty()) reservations_.remove_path(i, paths_[i]);
      paths_[i] = Path{};
    }
  }
  return false;
}

bool RepairSolver::build_delay_propagation(std::string* error) {
  int latest_reference = current_time_;
  for (const int i : active_) {
    if (!agents_[i].reference_path.empty()) {
      latest_reference = std::max(latest_reference, agents_[i].reference_path.arrival_time());
    }
  }
  // Generous guard against deadlock; a correct input never comes close.
  const int max_time = std::max(horizon_, latest_reference) * 4 + 100;
  std::optional<std::vector<Path>> paths =
      propagate_delays(*graph_, agents_, current_time_, max_time, error);
  if (!paths) return false;
  for (const int i : active_) {
    paths_[i] = std::move((*paths)[i]);
    reservations_.add_path(i, paths_[i]);
  }
  return true;
}

std::vector<int> RepairSolver::select_neighbourhood(int size, NeighbourhoodStrategy strategy,
                                                    Random& random) {
  std::vector<int> group;
  std::vector<char> chosen(agents_.size(), 0);

  if (strategy == NeighbourhoodStrategy::kDelayBased) {
    long long total = 0;
    for (const int i : active_) total += std::max(0LL, delay_of(i));
    if (total > 0) {
      // Seed train: picked with probability proportional to its delay.
      double ticket = random.uniform() * static_cast<double>(total);
      int seed_agent = active_.back();
      for (const int i : active_) {
        const long long d = std::max(0LL, delay_of(i));
        if (d == 0) continue;
        if (ticket < static_cast<double>(d)) {
          seed_agent = i;
          break;
        }
        ticket -= static_cast<double>(d);
      }
      group.push_back(seed_agent);
      chosen[seed_agent] = 1;

      // Cells on the seed train's shortest route.
      const std::vector<int>& dist = distances(agents_[seed_agent].target_cell);
      std::vector<char> on_route(graph_->num_cells(), 0);
      int state = start_state(seed_agent);
      on_route[state_cell(state)] = 1;
      while (dist[state] > 0) {
        for (const int next : graph_->successors(state)) {
          if (dist[next] == dist[state] - 1) {
            state = next;
            break;
          }
        }
        on_route[state_cell(state)] = 1;
      }
      // Trains whose current plan uses one of those cells are in its way.
      std::vector<int> blockers;
      for (const int i : active_) {
        if (chosen[i]) continue;
        for (const int s : paths_[i].states) {
          if (on_route[state_cell(s)]) {
            blockers.push_back(i);
            break;
          }
        }
      }
      random.shuffle(blockers);
      for (const int i : blockers) {
        if (static_cast<int>(group.size()) >= size) break;
        group.push_back(i);
        chosen[i] = 1;
      }
    }
  }

  // Fill the rest uniformly at random.
  if (static_cast<int>(group.size()) < size) {
    std::vector<int> rest;
    for (const int i : active_) {
      if (!chosen[i]) rest.push_back(i);
    }
    random.shuffle(rest);
    for (const int i : rest) {
      if (static_cast<int>(group.size()) >= size) break;
      group.push_back(i);
    }
  }
  return group;
}

void RepairSolver::order_group(std::vector<int>& group, ReplanOrder order, Random& random) const {
  switch (order) {
    case ReplanOrder::kRandom:
      random.shuffle(group);
      break;
    case ReplanOrder::kMostDelayedFirst:
      std::sort(group.begin(), group.end(), [&](int a, int b) {
        const long long da = delay_of(a);
        const long long db = delay_of(b);
        return da != db ? da > db : a < b;
      });
      break;
    case ReplanOrder::kShortestRouteFirst:
      std::sort(group.begin(), group.end(), [&](int a, int b) {
        const int ta = free_flow_[a] - agents_[a].earliest_move_time;
        const int tb = free_flow_[b] - agents_[b].earliest_move_time;
        return ta != tb ? ta < tb : a < b;
      });
      break;
    case ReplanOrder::kAgentId:
      std::sort(group.begin(), group.end(),
                [&](int a, int b) { return agents_[a].id < agents_[b].id; });
      break;
  }
}

SolveResult RepairSolver::solve(InitialSolution initial, const LnsSettings& settings) {
  if (settings.group_size < 1) throw std::invalid_argument("LnsSettings: group_size must be >= 1");

  const Clock::time_point start = Clock::now();
  Random random(settings.seed);
  SolveResult result;

  // Reset any previous solution.
  for (const int i : active_) {
    if (!paths_[i].empty()) reservations_.remove_path(i, paths_[i]);
    paths_[i] = Path{};
  }

  std::string error;
  bool built = false;
  if (initial == InitialSolution::kDelayPropagation) {
    built = build_delay_propagation(&error);
  } else {
    built = build_prioritized(random, settings.max_expansions_per_search);
    if (!built) error = "prioritized planning found no plan";
  }
  if (!built) {
    result.success = false;
    result.message = error;
    result.runtime_seconds = seconds_since(start);
    return result;
  }

  sum_of_costs_ = 0;
  int makespan = current_time_;
  for (const int i : active_) {
    sum_of_costs_ += paths_[i].arrival_time();
    makespan = std::max(makespan, paths_[i].arrival_time());
  }
  horizon_ = std::max(horizon_, makespan + (makespan - current_time_));

  long long delay = total_delay();
  result.initial_delay = delay;
  result.initial_solution_seconds = seconds_since(start);
  result.curve.push_back({result.initial_solution_seconds, 0, delay, sum_of_costs_});

  const int group_size = std::min<int>(settings.group_size, static_cast<int>(active_.size()));
  int iteration = 0;
  std::vector<Path> saved;
  while (group_size > 0) {
    if (settings.stop_at_zero_delay && delay == 0) break;
    if (settings.max_iterations >= 0 && iteration >= settings.max_iterations) break;
    if (settings.time_budget_seconds > 0 && seconds_since(start) >= settings.time_budget_seconds) {
      break;
    }
    ++iteration;

    std::vector<int> group = select_neighbourhood(group_size, settings.neighbourhood, random);
    order_group(group, settings.replan_order, random);

    long long old_cost = 0;
    saved.clear();
    for (const int i : group) {
      old_cost += paths_[i].arrival_time();
      saved.push_back(paths_[i]);
      reservations_.remove_path(i, paths_[i]);
      paths_[i] = Path{};
    }

    bool ok = true;
    long long new_cost = 0;
    for (const int i : group) {
      std::optional<Path> path = plan_single(i, settings.max_expansions_per_search);
      if (!path) {
        ok = false;
        break;
      }
      paths_[i] = std::move(*path);
      reservations_.add_path(i, paths_[i]);
      new_cost += paths_[i].arrival_time();
    }

    if (ok && new_cost <= old_cost) {
      ++result.accepted_iterations;
      sum_of_costs_ += new_cost - old_cost;
      if (new_cost < old_cost) {
        delay = total_delay();
        result.curve.push_back({seconds_since(start), iteration, delay, sum_of_costs_});
      }
    } else {
      if (!ok) ++result.failed_iterations;
      // Remove every new path before restoring any old one.
      for (const int i : group) {
        if (!paths_[i].empty()) reservations_.remove_path(i, paths_[i]);
      }
      for (std::size_t g = 0; g < group.size(); ++g) {
        const int i = group[g];
        paths_[i] = std::move(saved[g]);
        reservations_.add_path(i, paths_[i]);
      }
    }
  }

  result.success = true;
  result.iterations = iteration;
  result.runtime_seconds = seconds_since(start);
  result.final_delay = delay;
  result.sum_of_costs = sum_of_costs_;
  result.paths = paths_;
  result.free_flow_arrivals = free_flow_;
  return result;
}

}  // namespace rail_recovery
