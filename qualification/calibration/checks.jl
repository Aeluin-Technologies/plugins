using Test
include("allocation.jl")

@testset "Sector allocations and imputation" begin
    @test allocate([3.0, 5], [2.0, 1], [4.0, 2], 80.0) ≈ [30, 50]
    @test allocate([3.0, 5], [2.0, 1], [4.0, 2], nothing) ≈ [1.5, 2.5]
    @test_throws ArgumentError allocate([3.0], [1.0], [0.0], 80.0)
    @test_throws ArgumentError allocate([0.0], [1.0], [1.0], 80.0)
    @test_throws ArgumentError allocate([1.0], [1.0], [1.0], NaN)
    @test_throws DimensionMismatch allocate([1.0], [1.0, 3], [1.0], 10.0)
    @test wage_fill([10.0, 15, 5], [6.0, 12, 9], 3) ≈ 3.6
    @test wage_fill([10.0, 15, 5], [6.0, 12, 0], 3) ≈ 3.6
    @test_throws ArgumentError wage_fill([0.0, 5], [1.0, 4], 2)
    @test employed(missing) == 100
    @test employed(0.0) == 0
    @test employed(0.345) ≈ 345
    @test verify([10.0, 20], [10.0, 20]) == 0.0
    @test_throws ArgumentError verify([10.0, 20], [11.0, 19])
    @test_throws ArgumentError verify([10.0, 20], [Inf, 20])
    @test_throws DimensionMismatch verify([10.0, 20], [10.0])
end
