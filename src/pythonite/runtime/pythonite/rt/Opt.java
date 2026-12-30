package pythonite.rt;

import java.lang.annotation.*;

/** Default value for an optional parameter. Pythonite's compiler fills it in at the call. */
@Retention(RetentionPolicy.CLASS)
@Target(ElementType.PARAMETER)
public @interface Opt { String value(); }
