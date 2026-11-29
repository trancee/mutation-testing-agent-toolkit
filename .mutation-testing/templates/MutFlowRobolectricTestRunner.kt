package ch.trancee.mutation.robolectric

import io.github.anschnapp.mutflow.junit4.MutFlowRun
import org.junit.runner.notification.RunNotifier
import org.junit.runners.model.FrameworkMethod
import org.junit.runners.model.Statement
import org.robolectric.RobolectricTestRunner
import org.robolectric.internal.bytecode.InstrumentationConfiguration

class MutFlowRobolectricTestRunner(testClass: Class<*>) : RobolectricTestRunner(testClass) {
    private val mutflow = MutFlowRun(testClass)

    override fun createClassLoaderConfig(method: FrameworkMethod): InstrumentationConfiguration =
        InstrumentationConfiguration.Builder(super.createClassLoaderConfig(method))
            .doNotAcquirePackage("io.github.anschnapp.mutflow.")
            .build()

    override fun getHelperTestRunner(bootstrappedTestClass: Class<*>): HelperTestRunner =
        object : HelperTestRunner(bootstrappedTestClass) {
            override fun methodBlock(method: FrameworkMethod): Statement =
                mutflow.wrap(super.methodBlock(method))

            override fun methodInvoker(method: FrameworkMethod, test: Any): Statement =
                mutflow.budget("${testClass.name}::${frameworkMethod.name}", super.methodInvoker(method, test))
        }

    override fun run(notifier: RunNotifier) {
        require(mutflow.wrapTestMethods) {
            "MutFlowRobolectricTestRunner requires @MutFlowTest(wrapTestMethods = true); " +
                "do not call MutFlow.underTest inside wrapped tests"
        }
        val methods = children
        require(methods.map { it.method }.distinct().size == methods.size) {
            "MutFlowRobolectricTestRunner supports one Robolectric SDK variant per test method"
        }
        mutflow.run(notifier) { super.run(it) }
    }
}
