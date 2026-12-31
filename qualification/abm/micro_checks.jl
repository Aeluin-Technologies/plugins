using Test
include("micro_metrics.jl")

@testset "Independent labor and inequality invariants" begin
    @test gini([1, 1, 1]) == 0
    @test gini([0, 0, 6]) ≈ 2/3
    @test gini([6, 2, 1]) ≈ gini([100, 200, 600])
    @test_throws ArgumentError gini([-1, 3])
    @test_throws ArgumentError gini([0, 0])
    @test_throws ArgumentError gini([NaN, 1])
    @test valid_graph([1, 2, 3], [1, 2], [1, 1, 0], [2, 0])
    @test_throws ArgumentError valid_graph([2, 1], [1], [1, 1], [2])
    @test_throws ArgumentError valid_graph([1, 2], [1], [1, 2], [1])
    @test_throws ArgumentError valid_graph([1, 2], [1], [1, 0], [2])
    @test_throws ArgumentError valid_graph([1, 2], [2], [1, 0], [1])
    flow = mobility([0, 1, 2, 2, 3], [1, 0, 1, 3, 3], [1, 1, 2])
    @test flow.hired == flow.lost == flow.retained == flow.cross == 1
    @test flow.switches == 2
    @test flow.routes == Set([(2,1), (2,3)])
    @test_throws DimensionMismatch mobility([1], [1, 1], [1])
end
