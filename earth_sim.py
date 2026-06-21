import random, math

# -----------------------------
# 1) "지구" 환경: 온도/바다/대기/산소/영양분
# -----------------------------
class Earth:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        # 초기 조건(형성 초기 느낌)
        self.time = 0
        self.temp = self.rng.uniform(250, 330)        # K-ish
        self.ocean = self.rng.uniform(0.0, 0.6)       # 바다 비율 (0~1)
        self.atmo = self.rng.uniform(0.2, 1.0)        # 대기량 (0~1)
        self.o2 = self.rng.uniform(0.0, 0.05)         # 산소 비율(0~1)
        self.nutrients = self.rng.uniform(0.2, 1.0)   # 영양분(0~1)
        self.disaster_rate = self.rng.uniform(0.02, 0.08)  # 재난 확률

    def step(self):
        self.time += 1

        # 기후 드리프트(천천히 왔다갔다)
        drift = self.rng.uniform(-1.5, 1.5)
        ocean_cooling = -2.0 * (self.ocean - 0.3)     # 바다가 많으면 안정/완충
        atmo_warming =  2.0 * (self.atmo - 0.5)       # 대기가 많으면 온실효과 느낌(아주 단순)
        self.temp += drift + ocean_cooling + atmo_warming

        # 바다/대기/영양분도 조금씩 변함
        self.ocean = min(1.0, max(0.0, self.ocean + self.rng.uniform(-0.01, 0.01)))
        self.atmo  = min(1.0, max(0.0, self.atmo  + self.rng.uniform(-0.01, 0.01)))
        self.nutrients = min(1.0, max(0.0, self.nutrients + self.rng.uniform(-0.03, 0.03)))

        # 가끔 큰 사건: 운석/화산/빙하기 같은 거
        event = None
        if self.rng.random() < self.disaster_rate:
            roll = self.rng.random()
            if roll < 0.33:
                # 운석: 온도 급변 + 영양분 증가(먼지/물질) or 감소(차단) 랜덤
                shock = self.rng.uniform(-25, 20)
                self.temp += shock
                self.nutrients = min(1.0, max(0.0, self.nutrients + self.rng.uniform(-0.2, 0.25)))
                event = f"☄️ impact (temp {shock:+.1f})"
            elif roll < 0.66:
                # 화산: 대기 증가 + 단기 냉각
                self.atmo = min(1.0, self.atmo + self.rng.uniform(0.05, 0.2))
                self.temp += self.rng.uniform(-15, -3)
                event = "🌋 volcanism"
            else:
                # 빙하기/온난화 장기편향(몇 턴 지속되는 느낌은 그냥 temp 드리프트로 흉내)
                bias = self.rng.choice([-1.2, 1.2])
                self.temp += bias * 8
                event = "🧊 climate swing" if bias < 0 else "🔥 climate swing"

        # 산소는 광합성 생물이 많을수록 올라가게 (외부에서 업데이트함)
        return event


# -----------------------------
# 2) 생물 개체: "유전자" 4개만 들고 진화
# -----------------------------
# genes:
#   tol:  온도 허용폭 (클수록 생존 쉬움, 대신 번식 비용↑)
#   photo: 광합성 능력 (있으면 영양분 덜 의존 + 산소 생성)
#   speed: 이동/포식 회피/포식 성공에 약간 도움(단순)
#   size:  크기(에너지 소모↑, 경쟁↑)
class Creature:
    def __init__(self, rng, genes=None):
        self.rng = rng
        if genes is None:
            self.tol = rng.uniform(8, 25)
            self.photo = rng.uniform(0.0, 1.0)
            self.speed = rng.uniform(0.0, 1.0)
            self.size = rng.uniform(0.2, 1.2)
        else:
            self.tol, self.photo, self.speed, self.size = genes

        self.energy = rng.uniform(0.2, 1.0)

    def genome(self):
        return (self.tol, self.photo, self.speed, self.size)

    def mutate(self):
        # 돌연변이: 각 유전자에 작은 변화, 가끔 큰 점프
        def m(x, scale, lo, hi):
            jump = self.rng.random() < 0.05
            dx = self.rng.gauss(0, scale * (4 if jump else 1))
            return min(hi, max(lo, x + dx))

        return (
            m(self.tol,   1.0,  3, 45),
            m(self.photo, 0.08, 0, 1),
            m(self.speed, 0.08, 0, 1),
            m(self.size,  0.08, 0.1, 2.0),
        )

    def step(self, earth: Earth):
        # 환경 적합도: 온도/산소/영양분
        # 온도: 최적은 290K 근처라고 가정(진짜 아님. 그냥 룰)
        opt = 290
        temp_penalty = abs(earth.temp - opt) / max(1e-6, self.tol)
        temp_fit = math.exp(-temp_penalty)

        # 산소: 광합성은 산소 낮아도 가능, 비광합성은 산소가 너무 낮으면 불리
        o2_need = 0.15 * (1 - self.photo)
        o2_fit = 1.0 if earth.o2 >= o2_need else (earth.o2 / max(1e-6, o2_need))

        # 먹이: 광합성 있으면 덜 의존
        need = 0.45 + 0.35 * self.size + 0.25 * (1 - self.photo)
        food = earth.nutrients + 0.25 * self.photo
        food_fit = min(1.2, food / max(1e-6, need))

        # 최종 생존/에너지
        fit = temp_fit * o2_fit * food_fit
        # 에너지 변화 (너무 큰 tol/size는 비용)
        cost = 0.06 * (self.tol / 20) + 0.08 * self.size
        gain = 0.12 * fit
        self.energy += gain - cost

        # 생존 여부
        alive = self.energy > 0.0 and (self.rng.random() < min(0.98, 0.15 + 0.85 * fit))
        return alive, fit

    def can_reproduce(self):
        return self.energy >= 1.0

    def reproduce(self):
        # 번식하면 에너지 나눠 갖고, 자식은 돌연변이
        self.energy *= 0.55
        child = Creature(self.rng, genes=self.mutate())
        child.energy = 0.45
        return child


def summarize(pop):
    if not pop:
        return {}
    n = len(pop)
    avg = lambda f: sum(f(c) for c in pop) / n
    return {
        "n": n,
        "tol": avg(lambda c: c.tol),
        "photo": avg(lambda c: c.photo),
        "speed": avg(lambda c: c.speed),
        "size": avg(lambda c: c.size),
    }


def run_sim(steps=300, start_pop=80, seed=None):
    rng = random.Random(seed)
    earth = Earth(seed=rng.randint(0, 10**9))
    pop = [Creature(rng) for _ in range(start_pop)]

    for t in range(steps):
        event = earth.step()

        # 생물 한 턴
        survivors = []
        total_photo = 0.0
        for c in pop:
            alive, fit = c.step(earth)
            if alive:
                survivors.append(c)
                total_photo += c.photo

        pop = survivors

        # 산소 업데이트: 광합성 비율이 높을수록 조금씩 상승
        if pop:
            photo_mean = total_photo / len(pop)
            earth.o2 = min(1.0, max(0.0, earth.o2 + 0.02 * (photo_mean - 0.3) + rng.uniform(-0.002, 0.002)))
        else:
            # 멸종하면 산소도 서서히 감소
            earth.o2 = max(0.0, earth.o2 - 0.003)

        # 번식
        babies = []
        for c in pop:
            if c.can_reproduce() and rng.random() < 0.55:
                babies.append(c.reproduce())
        pop.extend(babies)

        # 너무 많아지면 환경 수용력 느낌으로 컷
        cap = int(120 + 200 * earth.nutrients + 120 * earth.ocean)
        if len(pop) > cap:
            rng.shuffle(pop)
            pop = pop[:cap]

        # 가끔 로그
        if (t + 1) % 50 == 0 or (event and (t + 1) % 10 == 0):
            s = summarize(pop)
            print(f"[t={t+1:03d}] temp={earth.temp:6.1f} o2={earth.o2:4.2f} nut={earth.nutrients:4.2f} pop={s.get('n',0):4d}  event={event or '-'}")
            if pop:
                print(f"        genes avg: tol={s['tol']:.1f} photo={s['photo']:.2f} speed={s['speed']:.2f} size={s['size']:.2f}")

        # 완전 멸종이면 새로 시작(확률적으로 생명 다시 등장)
        if not pop and rng.random() < 0.25:
            pop = [Creature(rng) for _ in range(rng.randint(20, 60))]
            print(f"[t={t+1:03d}] 🌱 abiogenesis-ish: life reappears! pop={len(pop)}")

    return earth, pop


if __name__ == "__main__":
    # seed=None이면 실행할 때마다 달라짐!
    run_sim(steps=300, start_pop=90, seed=None)