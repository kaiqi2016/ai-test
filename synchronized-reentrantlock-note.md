# synchronized 和 ReentrantLock 代码示例笔记

## 1. 这篇文章要解决什么问题？

多个线程同时修改同一份共享数据时，程序可能出现错误结果。锁的作用就是：

> 同一时刻，只允许一个线程进入关键代码区域，避免共享数据被并发修改到不一致。

文章重点比较了 Java 中两种常见锁机制：

- `synchronized`
- `ReentrantLock`

它们都能实现互斥，但使用方式、灵活性和适用场景不同。

---

## 2. 线程不安全示例

文章中的核心代码可以简化为：

```java
public class ThreadSafeSample {
    public int sharedState;

    public void nonSafeAction() {
        while (sharedState < 100000) {
            int former = sharedState++;
            int latter = sharedState;

            if (former != latter - 1) {
                System.out.printf(
                    "Observed data race, former is " + former + ", latter is " + latter
                );
            }
        }
    }
}
```

关键代码是：

```java
int former = sharedState++;
int latter = sharedState;
```

很多人会误以为 `sharedState++` 是一步完成的。实际上，它大致可以拆成：

```java
int temp = sharedState;
sharedState = sharedState + 1;
int former = temp;
```

如果两个线程同时执行，可能出现：

```text
sharedState = 100

线程 A 读到 100
线程 B 读到 100

线程 A 写回 101
线程 B 写回 101
```

本来两个线程都执行了一次加一，结果应该是 `102`，但实际可能只得到 `101`。

这就是数据竞争。

---

## 3. 为什么会输出 data race？

代码中有判断：

```java
if (former != latter - 1) {
    System.out.printf("Observed data race");
}
```

正常情况下，如果没有其他线程插入修改：

```text
former = 100
latter = 101
latter - 1 = 100
```

所以：

```java
former == latter - 1
```

但是如果在两次读取之间，其他线程修改了 `sharedState`，就可能变成：

```text
former = 13097
latter = 13099
```

此时：

```java
former != latter - 1
```

说明中间有别的线程插进来改了共享状态。

---

## 4. 用 synchronized 修复

可以把关键代码放进 `synchronized` 代码块：

```java
synchronized (this) {
    int former = sharedState++;
    int latter = sharedState;

    if (former != latter - 1) {
        System.out.printf("Observed data race");
    }
}
```

含义是：

> 线程进入这段代码前，必须先拿到 `this` 这把锁。

同一时刻，只能有一个线程执行这段代码。可以理解为：

```text
线程 A 进入房间，锁门，修改数据，开门出来
线程 B 必须等线程 A 出来后才能进去
```

这段被保护起来的代码叫做临界区。

---

## 5. synchronized 保护了什么？

`synchronized` 主要提供三个能力：

### 5.1 原子性

一组操作不会执行到一半时被其他线程插入。

例如：

```java
int former = sharedState++;
int latter = sharedState;
```

这两行放在同一个 `synchronized` 代码块中，就能避免其他线程在中间插入修改。

### 5.2 可见性

一个线程修改共享变量后，其他线程能看到修改结果。

### 5.3 有序性

避免某些指令重排破坏多线程语义。

---

## 6. synchronized 方法和代码块

普通同步方法：

```java
public synchronized void method() {
    // do something
}
```

大致等价于：

```java
public void method() {
    synchronized (this) {
        // do something
    }
}
```

也就是说，普通 `synchronized` 方法锁的是当前对象：`this`。

静态同步方法：

```java
public static synchronized void method() {
    // do something
}
```

大致等价于：

```java
public static void method() {
    synchronized (ClassName.class) {
        // do something
    }
}
```

静态 `synchronized` 方法锁的是类对象：`ClassName.class`。

---

## 7. ReentrantLock 基本写法

`ReentrantLock` 的典型写法是：

```java
ReentrantLock lock = new ReentrantLock();

lock.lock();
try {
    // do something
} finally {
    lock.unlock();
}
```

重点是：

```java
lock.unlock();
```

必须放在 `finally` 中。

原因是，如果业务代码抛异常：

```java
lock.lock();
try {
    int x = 1 / 0;
} finally {
    lock.unlock();
}
```

即使中间代码出错，`finally` 仍然会执行，锁可以被释放。

如果没有 `finally`，异常发生后锁可能永远不释放，其他线程会一直阻塞。

---

## 8. 什么是可重入？

`ReentrantLock` 的名字里有 `Reentrant`，意思是“可重入”。

可重入指的是：

> 一个线程已经拿到某把锁之后，可以再次进入需要同一把锁的代码。

例如：

```java
public synchronized void a() {
    b();
}

public synchronized void b() {
}
```

同一个线程进入 `a()` 时已经拿到了 `this` 锁，再调用 `b()` 时仍然可以进入。

如果锁不可重入，线程就会自己等待自己，导致死锁。

注意：`synchronized` 和 `ReentrantLock` 都是可重入锁。

---

## 9. 公平锁示例

创建公平锁：

```java
ReentrantLock fairLock = new ReentrantLock(true);
```

这里的 `true` 表示公平锁。

公平锁的规则类似排队：

```text
线程 A 先来
线程 B 后来
线程 C 再来

锁释放后，优先给 A
```

非公平锁：

```java
ReentrantLock lock = new ReentrantLock();
```

或者：

```java
ReentrantLock lock = new ReentrantLock(false);
```

非公平锁不严格按照等待顺序分配锁，后来的线程也可能直接抢到锁。

一般情况下，非公平锁吞吐量更高，因为严格排队需要额外调度成本。

---

## 10. lockInterruptibly 示例

文章中 `ArrayBlockingQueue` 的 `take()` 方法使用了：

```java
lock.lockInterruptibly();
```

它和普通的：

```java
lock.lock();
```

区别是：

- `lock()`：如果拿不到锁，就一直等待。
- `lockInterruptibly()`：等待锁时可以响应中断。

如果线程正在等待锁，另一个线程调用：

```java
thread.interrupt();
```

那么使用 `lockInterruptibly()` 等锁的线程可以从等待中醒来，并抛出 `InterruptedException`。

---

## 11. Condition 是什么？

文章中提到 `ArrayBlockingQueue` 使用两个条件变量：

```java
private final Condition notEmpty;
private final Condition notFull;

public ArrayBlockingQueue(int capacity, boolean fair) {
    this.items = new Object[capacity];
    lock = new ReentrantLock(fair);
    notEmpty = lock.newCondition();
    notFull = lock.newCondition();
}
```

两个条件变量的含义是：

```java
notEmpty
```

表示：

> 队列不是空的，可以取元素。

```java
notFull
```

表示：

> 队列不是满的，可以放元素。

可以把 `Condition` 理解为不同的等待室：

- 想取元素的线程，在 `notEmpty` 上等待。
- 想放元素的线程，在 `notFull` 上等待。

条件满足后，只唤醒对应等待室里的线程。

---

## 12. take 方法讲解

文章中的 `take()` 方法：

```java
public E take() throws InterruptedException {
    final ReentrantLock lock = this.lock;
    lock.lockInterruptibly();

    try {
        while (count == 0)
            notEmpty.await();

        return dequeue();
    } finally {
        lock.unlock();
    }
}
```

逐行理解：

```java
final ReentrantLock lock = this.lock;
```

拿到队列内部使用的锁。

```java
lock.lockInterruptibly();
```

尝试加锁。如果等待锁的过程中被中断，可以退出等待。

```java
while (count == 0)
    notEmpty.await();
```

如果队列为空，就在 `notEmpty` 条件上等待。

这里用 `while`，不是 `if`，因为线程被唤醒后，不代表条件一定满足。醒来后必须重新检查：

```java
count == 0
```

如果队列还是空，就继续等待。

```java
return dequeue();
```

队列不为空后，真正取出元素。

```java
finally {
    lock.unlock();
}
```

最后释放锁。

---

## 13. enqueue 方法讲解

文章中的 `enqueue()` 方法：

```java
private void enqueue(E e) {
    final Object[] items = this.items;

    items[putIndex] = e;

    if (++putIndex == items.length)
        putIndex = 0;

    count++;

    notEmpty.signal();
}
```

逐行理解：

```java
items[putIndex] = e;
```

把元素放进数组。

```java
if (++putIndex == items.length)
    putIndex = 0;
```

这是循环队列的写法。

比如数组长度是 5：

```text
0 1 2 3 4
```

当 `putIndex` 增加到 5 时，重新回到 0。

```java
count++;
```

队列中的元素数量加 1。

```java
notEmpty.signal();
```

通知正在等待 `notEmpty` 条件的线程：

> 队列现在不是空的了，可以来取元素了。

---

## 14. take 和 enqueue 的整体流程

假设队列一开始是空的：

```text
线程 A 调用 take()
发现 count == 0
进入 notEmpty.await()
线程 A 睡眠等待
```

然后线程 B 放入元素：

```text
线程 B 调用 put()
执行 enqueue()
count++
调用 notEmpty.signal()
唤醒线程 A
```

线程 A 醒来：

```text
重新检查 count
发现 count > 0
执行 dequeue()
取走元素
```

---

## 15. synchronized 和 ReentrantLock 怎么选？

### 优先使用 synchronized 的场景

如果只是简单保护共享变量：

```java
synchronized (this) {
    // 修改共享数据
}
```

`synchronized` 更简单，也不容易忘记释放锁。

### 使用 ReentrantLock 的场景

如果需要下面这些能力，可以考虑 `ReentrantLock`：

- 尝试获取锁，而不是一直等待。
- 等待锁时支持超时。
- 等待锁时支持中断。
- 需要公平锁。
- 需要多个条件队列，也就是 `Condition`。

典型写法：

```java
lock.lock();
try {
    // 修改共享数据
} finally {
    lock.unlock();
}
```

如果还需要等待某个条件成立：

```java
Condition condition = lock.newCondition();

condition.await();
condition.signal();
```

---

## 16. 性能理解

不能简单说：

> `synchronized` 一定比 `ReentrantLock` 慢。

早期 Java 中，`synchronized` 的性能确实较弱。但 Java 6 以后，JVM 对它做了很多优化，例如：

- 偏向锁
- 轻量级锁
- 自旋锁
- 锁膨胀优化

所以现在更合理的判断是：

- 简单同步需求：优先考虑 `synchronized`。
- 复杂同步需求：考虑 `ReentrantLock`。
- 是否更快：结合实际竞争情况和性能测试判断。

---

## 17. 一句话总结

`synchronized` 是 Java 内置的简单锁，安全省心；`ReentrantLock` 是功能更强的手动锁，可以实现公平、超时、中断和条件等待。选择哪一个，不要只看性能传闻，而要看代码需要什么同步能力。
