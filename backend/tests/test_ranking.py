from app.services.ranking import rank_similar


def test_same_subject_ranks_first():
    words = [[1.0, 0.0], [0.0, 1.0]]
    scores = rank_similar([1.0, 0.0], [[0.0, 1.0], [1.0, 0.0]], words)
    assert scores[1] > scores[0]
    assert abs(scores[1] - 1.0) < 1e-6


def test_no_candidates():
    assert rank_similar([1.0, 0.0], [], [[1.0, 0.0]]) == []
