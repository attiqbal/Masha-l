from mashal.reading_check.progress import HEIGHT, PAD, TOP, chart_points


def test_empty():
    assert chart_points([]) is None


def test_one_point_is_centred():
    c = chart_points([12])
    assert len(c.points) == 1
    assert c.points[0].x == c.width / 2


def test_points_scale_to_the_highest_value():
    c = chart_points([0, 10, 40])
    assert [p.value for p in c.points] == [0, 10, 40]
    assert c.points[0].y == HEIGHT - PAD  # zero sits on the axis
    assert c.points[-1].y == TOP  # the highest value reaches the top, below its label
    assert c.points[0].x < c.points[1].x < c.points[2].x


def test_all_zero_does_not_divide_by_zero():
    c = chart_points([0, 0])
    assert all(p.y == HEIGHT - PAD for p in c.points)
