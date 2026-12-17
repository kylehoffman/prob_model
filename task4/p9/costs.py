"""Planning arithmetic only. No data files, API calls, or machine measurements."""


def show(name, calls, mb, stored_mb, seconds=1.1, scratch=512):
    retained = 1.1 * stored_mb
    print(f"{name:20} {calls:10,d} {mb:12,.1f} {calls*seconds/60:11,.1f}"
          f" {retained:12,.1f} {retained+scratch:12,.1f}")


if __name__ == "__main__":
    print("scope                     calls      MB body     minutes  MB retained      MB peak")
    for case, days, names, quotes, tp, qp in (
        ("quiet", 1, 4, 1, 2, 8), ("median", 1, 10, 2, 6, 15),
        ("busy", 1, 61, 13, 12, 30), ("archive", 72, 886, 204, 6, 15),
        ("year", 252, 3100, 714, 6, 15), ("decade", 2520, 31000, 7140, 6, 15),
    ):
        t, q, bars = names * tp, quotes * qp, names * 16 * 60
        show(case, t + q + 16 * days, (t + q)*1.1 + bars*.0001,
             t*.24 + q*.32 + bars*.000032)
        extra = 15 * t
        show(" + prior ticks", extra, extra*1.1, extra*.24)
        daily = days + 26
        pm = days + 20
        rows = 1138 * (daily + 150 * pm)
        show(" + reconstruction", 6*daily + 19*pm, rows*.0001, rows*.000032)

    for refreshes in (1, 22, 52, 520):
        show(f"public x{refreshes}", 201*refreshes, 12*refreshes, 6*refreshes, 2, 64)
        show(f"paid x{refreshes}", 6*refreshes, 3*refreshes, 1.5*refreshes, 1, 64)
